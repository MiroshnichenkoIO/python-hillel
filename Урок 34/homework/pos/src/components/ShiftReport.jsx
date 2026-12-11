import Modal from '@/components/Modal.jsx'
import { formatMoney, toKopecks } from '@/money.js'

const ROWS = [
  ['sales', 'Продажі'],
  ['refunds', 'Повернення'],
  ['card', 'Картка'],
  ['cash_start', 'Готівка на початок'],
  ['cash', 'Виручка готівкою'],
  ['cash_in', 'Внесено'],
  ['cash_out', 'Вилучено'],
  ['cash_left', 'Готівки в касі'],
]

function formatTime(time) {
  return new Date(time).toLocaleString('uk')
}

export default function ShiftReport({ shift, onClose }) {
  const name = shift.closed_at ? 'Z-звіт' : 'X-звіт'

  return (
    <Modal title={`${name} №${shift.id}`} onClose={onClose}>
      <div className="receipt">
        <p>
          {shift.cashier}
          <br />
          {formatTime(shift.opened_at)} –{' '}
          {shift.closed_at ? formatTime(shift.closed_at) : 'зміна триває'}
        </p>
        <p className="row">
          Чеків <strong>{shift.totals.receipts}</strong>
        </p>
        {ROWS.map(([row, title]) => (
          <p className="row" key={row}>
            {title}
            <strong>{formatMoney(toKopecks(shift.totals[row]))}</strong>
          </p>
        ))}
        <p className="note">Навчальний звіт</p>
      </div>
      <div className="row no-print">
        <button onClick={() => window.print()}>Друк</button>
        <button className="primary" onClick={onClose}>
          Закрити
        </button>
      </div>
    </Modal>
  )
}
