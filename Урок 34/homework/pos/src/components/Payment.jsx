import { useState } from 'react'
import Modal from '@/components/Modal.jsx'
import { formatMoney, toAmount, toKopecks } from '@/money.js'

const METHODS = [
  ['cash', 'Готівка'],
  ['card', 'Картка'],
  ['mixed', 'Змішана'],
]
const BILLS = [100, 200, 500, 1000]

export default function Payment({
  total,
  startMethod = 'cash',
  onPay,
  onClose,
}) {
  const [method, setMethod] = useState(startMethod)
  const [cardAmount, setCardAmount] = useState('')
  const [received, setReceived] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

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
      await onPay(
        payments
          .filter(({ amount }) => amount > 0)
          .map((item) => ({ ...item, amount: toAmount(item.amount) })),
        cash > 0 ? change : 0,
      )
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
            <div className="methods bills">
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
