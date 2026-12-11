import { useState } from 'react'
import Modal from '@/components/Modal.jsx'
import { formatMoney, toKopecks } from '@/money.js'

export default function Order({ order, onPay, onIssue, onClose }) {
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function handleIssue() {
    setSaving(true)
    setError('')
    try {
      await onIssue()
    } catch (e) {
      setError(e.message)
      setSaving(false)
    }
  }

  return (
    <Modal title={`Замовлення №${order.id}`} onClose={onClose}>
      <p>
        {order.first_name} {order.last_name}
        <br />
        <small>{new Date(order.created_at).toLocaleString('uk')}</small>
      </p>
      <ul>
        {order.items.map((item) => (
          <li key={item.id}>
            <span>{item.name}</span>
            <div className="row">
              <small>
                {item.quantity} {item.unit}
              </small>
              <span>{formatMoney(toKopecks(item.cost))}</span>
            </div>
          </li>
        ))}
      </ul>
      <p className="row total">
        Разом <strong>{formatMoney(toKopecks(order.total))}</strong>
      </p>
      {!order.paid && (
        <p className="note">
          Покупець обрав оплату{' '}
          {order.payment === 'cash' ? 'готівкою' : 'карткою'}
        </p>
      )}
      {order.problem && (
        <p className="error">Проблемне замовлення. Покличте менеджера</p>
      )}
      {order.paid && !order.problem && (
        <p className="note">
          Оплачено на сайті. Чек покупець отримує на email
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="row">
        <button onClick={onClose} disabled={saving}>
          Назад
        </button>
        {!order.paid && (
          <button className="primary" onClick={onPay}>
            До оплати
          </button>
        )}
        {order.paid && !order.problem && (
          <button className="primary" onClick={handleIssue} disabled={saving}>
            {saving ? 'Зберігаємо…' : 'Видати'}
          </button>
        )}
      </div>
    </Modal>
  )
}
