import { useState } from 'react'
import { post } from '@/api.js'
import Modal from '@/components/Modal.jsx'
import { formatMoney, getTotal, toAmount, toKopecks } from '@/money.js'

const METHODS = [
  ['cash', 'Готівка'],
  ['card', 'Картка'],
  ['mixed', 'Змішана'],
]
const BILLS = [200, 500, 1000]

export default function Payment({ cart, warehouse, onPaid, onClose }) {
  const [method, setMethod] = useState('cash')
  const [cardAmount, setCardAmount] = useState('')
  const [received, setReceived] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const total = getTotal(cart.lines)
  const card = { cash: 0, card: total, mixed: toKopecks(cardAmount) }[method]
  const cash = total - card
  const change = received === '' ? 0 : toKopecks(received) - cash
  const isRight =
    change >= 0 && (method !== 'mixed' || (card > 0 && card < total))

  function addBill(bill) {
    const sum = received === '' ? 0 : toKopecks(received)
    setReceived(String(sum / 100 + bill))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    const payments = [
      { method: 'cash', amount: cash },
      { method: 'card', amount: card },
    ]
    try {
      const sale = await post('/pos/sales/', {
        key: cart.key,
        warehouse: warehouse.id,
        lines: cart.lines.map(({ product, quantity }) => ({
          product: product.id,
          quantity: quantity.toFixed(3),
        })),
        payments: payments
          .filter(({ amount }) => amount > 0)
          .map((item) => ({ ...item, amount: toAmount(item.amount) })),
      })
      onPaid({ ...sale, change: cash > 0 ? change : 0 })
    } catch (e) {
      setError(e.message)
      setSaving(false)
    }
  }

  return (
    <Modal title={`До сплати ${formatMoney(total)}`} onClose={onClose}>
      <form onSubmit={handleSubmit}>
        <div className="methods">
          {METHODS.map(([value, name]) => (
            <button
              key={value}
              type="button"
              aria-pressed={method === value}
              onClick={() => setMethod(value)}
            >
              {name}
            </button>
          ))}
        </div>
        {method === 'mixed' && (
          <label>
            Карткою, ₴
            <input
              inputMode="decimal"
              value={cardAmount}
              onChange={(e) => setCardAmount(e.target.value)}
              autoFocus
            />
          </label>
        )}
        {method !== 'cash' && (
          <p>Проведіть оплату на терміналі, потім підтвердьте тут.</p>
        )}
        {method !== 'card' && (
          <>
            {method === 'mixed' && card > 0 && cash > 0 && (
              <p className="row">
                Готівкою <strong>{formatMoney(cash)}</strong>
              </p>
            )}
            <label>
              Отримано готівкою, ₴
              <input
                inputMode="decimal"
                value={received}
                onChange={(e) => setReceived(e.target.value)}
                placeholder="Без решти"
              />
            </label>
            <div className="methods">
              {BILLS.map((bill) => (
                <button
                  key={bill}
                  type="button"
                  onClick={() => addBill(bill)}
                >
                  +{bill}
                </button>
              ))}
            </div>
            <p className="row total">
              Решта <strong>{change >= 0 ? formatMoney(change) : '—'}</strong>
            </p>
          </>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="row">
          <button type="button" onClick={onClose} disabled={saving}>
            Назад
          </button>
          <button className="primary" disabled={!isRight || saving}>
            {saving ? 'Зберігаємо…' : 'Оплачено'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
