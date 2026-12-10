import { useState } from 'react'
import { post } from '@/api.js'
import Modal from '@/components/Modal.jsx'
import Quantity from '@/components/Quantity.jsx'
import { formatMoney, getCost } from '@/money.js'

export default function Refund({ sale, onRefunded, onClose }) {
  const [key, setKey] = useState(() => crypto.randomUUID())
  const [quantities, setQuantities] = useState({})
  const [method, setMethod] = useState(sale.payments[0].method)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const lines = sale.lines.filter((line) => Number(line.left) > 0)
  const total = lines.reduce(
    (sum, line) => sum + getCost(line.price, quantities[line.id] ?? 0),
    0,
  )

  function changeQuantity(id, quantity) {
    setKey(crypto.randomUUID())
    setQuantities({ ...quantities, [id]: quantity })
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      const refund = await post(`/pos/sales/${sale.id}/refund/`, {
        key,
        method,
        lines: lines
          .filter((line) => quantities[line.id] > 0)
          .map((line) => ({
            line: line.id,
            quantity: quantities[line.id].toFixed(3),
          })),
      })
      onRefunded(refund)
    } catch (e) {
      setError(e.message)
      setSaving(false)
    }
  }

  return (
    <Modal title={`Повернення до чека №${sale.id}`} onClose={onClose}>
      <form onSubmit={handleSubmit}>
        <ul>
          {lines.map((line) => (
            <li key={line.id}>
              <span>{line.name}</span>
              <div className="row">
                <Quantity
                  value={quantities[line.id] ?? 0}
                  max={Number(line.left)}
                  isWeight={line.is_weight}
                  onChange={(value) => changeQuantity(line.id, value)}
                />
                <small>
                  з {Number(line.left)} {line.unit}
                </small>
              </div>
            </li>
          ))}
        </ul>
        <label>
          Як повертаємо гроші
          <select value={method} onChange={(e) => setMethod(e.target.value)}>
            <option value="cash">Готівкою</option>
            <option value="card">На картку</option>
          </select>
        </label>
        <p className="row total">
          До повернення <strong>{formatMoney(total)}</strong>
        </p>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="row">
          <button type="button" onClick={onClose} disabled={saving}>
            Назад
          </button>
          <button className="primary" disabled={total === 0 || saving}>
            {saving ? 'Зберігаємо…' : 'Повернути'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
