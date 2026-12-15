import { useState } from 'react'
import Modal from '@/components/Modal.jsx'
import { formatMoney, toAmount, toKopecks } from '@/money.js'

const TEXTS = {
  in: { title: 'Внести готівку', button: 'Внести', hint: 'Розмінна монета' },
  out: { title: 'Вилучити готівку', button: 'Вилучити', hint: 'Інкасація' },
}

export default function CashMove({ kind, cashLeft, onMove, onClose }) {
  const [key] = useState(() => crypto.randomUUID())
  const [amount, setAmount] = useState('')
  const [comment, setComment] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const text = TEXTS[kind]
  const sum = toKopecks(amount)
  const isRight = sum > 0 && (kind === 'in' || sum <= cashLeft)

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      await onMove({ key, kind, amount: toAmount(sum), comment })
      onClose()
    } catch (e) {
      setError(e.message)
      setSaving(false)
    }
  }

  return (
    <Modal title={text.title} onClose={onClose}>
      <form onSubmit={handleSubmit}>
        <p className="row">
          Зараз у касі <strong>{formatMoney(cashLeft)}</strong>
        </p>
        <label>
          Сума, ₴
          <input
            inputMode="decimal"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            autoFocus
          />
        </label>
        <label>
          Коментар
          <input
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder={text.hint}
            maxLength="200"
          />
        </label>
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
            {saving ? 'Зберігаємо…' : text.button}
          </button>
        </div>
      </form>
    </Modal>
  )
}
