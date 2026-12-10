import { useState } from 'react'
import Modal from '@/components/Modal.jsx'
import { formatMoney, toKopecks } from '@/money.js'

const ROWS = [
  ['sales', 'Продажі'],
  ['refunds', 'Повернення'],
  ['cash', 'Готівка'],
  ['card', 'Картка'],
]

function formatTime(time) {
  return new Date(time).toLocaleString('uk')
}

export default function ShiftPanel({ shift, onClose }) {
  const [asking, setAsking] = useState(false)
  const [report, setReport] = useState(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function handleClose() {
    setSaving(true)
    setError('')
    try {
      setReport(await onClose())
      setAsking(false)
    } catch (e) {
      setError(e.message)
    }
    setSaving(false)
  }

  return (
    <>
      {shift && (
        <p className="card row shift">
          <span>
            Зміна №{shift.id}, {shift.cashier}
            <br />
            <small>з {formatTime(shift.opened_at)}</small>
          </span>
          <button onClick={() => setAsking(true)}>Закрити зміну</button>
        </p>
      )}
      {asking && (
        <Modal title="Закрити зміну?" onClose={() => setAsking(false)}>
          <p>Після цього продавати можна буде лише в новій зміні.</p>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <div className="row">
            <button onClick={() => setAsking(false)}>Назад</button>
            <button className="primary" onClick={handleClose} disabled={saving}>
              {saving ? 'Закриваємо…' : 'Закрити зміну'}
            </button>
          </div>
        </Modal>
      )}
      {report && (
        <Modal title={`Z-звіт №${report.id}`} onClose={() => setReport(null)}>
          <div className="receipt">
            <p>
              {report.cashier}
              <br />
              {formatTime(report.opened_at)} – {formatTime(report.closed_at)}
            </p>
            <p className="row">
              Чеків <strong>{report.totals.receipts}</strong>
            </p>
            {ROWS.map(([name, title]) => (
              <p className="row" key={name}>
                {title}
                <strong>{formatMoney(toKopecks(report.totals[name]))}</strong>
              </p>
            ))}
            <p className="note">Навчальний звіт</p>
          </div>
          <div className="row no-print">
            <button onClick={() => window.print()}>Друк</button>
            <button className="primary" onClick={() => setReport(null)}>
              Закрити
            </button>
          </div>
        </Modal>
      )}
    </>
  )
}
