import { useState } from 'react'
import CashMove from '@/components/CashMove.jsx'
import Modal from '@/components/Modal.jsx'
import ShiftReport from '@/components/ShiftReport.jsx'
import { formatMoney, toKopecks } from '@/money.js'

export default function ShiftPanel({ shift, waiting }) {
  const [opened, setOpened] = useState('')
  const [report, setReport] = useState(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const current = shift.shift
  const cashLeft = toKopecks(current?.totals.cash_left ?? 0)

  async function openWindow(name) {
    setError('')
    await shift.reload()
    setOpened(name)
  }

  function closeWindow() {
    setOpened('')
  }

  async function handleClose() {
    if (waiting > 0) {
      setError(`Ще не відправлено чеків: ${waiting}. Дочекайтесь зв'язку`)
      return
    }
    setSaving(true)
    setError('')
    try {
      setReport(await shift.close())
      closeWindow()
    } catch (e) {
      setError(e.message)
    }
    setSaving(false)
  }

  return (
    <>
      {current && (
        <div className="card shift">
          <p className="row">
            <span>
              Зміна №{current.id}, {current.cashier}
              <br />
              <small>
                з {new Date(current.opened_at).toLocaleString('uk')}
              </small>
            </span>
            <span>
              У касі
              <br />
              <strong>{formatMoney(cashLeft)}</strong>
            </span>
          </p>
          <div className="shift-buttons">
            <button onClick={() => openWindow('in')}>Внести</button>
            <button onClick={() => openWindow('out')}>Вилучити</button>
            <button onClick={() => openWindow('report')}>X-звіт</button>
            <button onClick={() => openWindow('close')}>Закрити зміну</button>
          </div>
        </div>
      )}
      {current && (opened === 'in' || opened === 'out') && (
        <CashMove
          kind={opened}
          cashLeft={cashLeft}
          onMove={shift.moveCash}
          onClose={closeWindow}
        />
      )}
      {current && opened === 'report' && (
        <ShiftReport shift={current} onClose={closeWindow} />
      )}
      {current && opened === 'close' && (
        <Modal title="Закрити зміну?" onClose={closeWindow}>
          <p className="row">
            Має бути готівки <strong>{formatMoney(cashLeft)}</strong>
          </p>
          <p>
            Перерахуйте гроші в касі. Після закриття продавати можна буде лише в
            новій зміні.
          </p>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <div className="row">
            <button onClick={closeWindow}>Назад</button>
            <button className="primary" onClick={handleClose} disabled={saving}>
              {saving ? 'Закриваємо…' : 'Закрити зміну'}
            </button>
          </div>
        </Modal>
      )}
      {report && <ShiftReport shift={report} onClose={() => setReport(null)} />}
    </>
  )
}
