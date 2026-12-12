import { useEffect, useState } from 'react'
import { get } from '@/api.js'
import Receipt from '@/components/Receipt.jsx'
import Refund from '@/components/Refund.jsx'
import ShiftPanel from '@/components/ShiftPanel.jsx'
import { formatMoney, toKopecks } from '@/money.js'

export default function Journal({ canRefund, shift, queue }) {
  const [sales, setSales] = useState([])
  const [summary, setSummary] = useState(null)
  const [number, setNumber] = useState('')
  const [sale, setSale] = useState(null)
  const [refunding, setRefunding] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([get('/pos/sales/'), get('/pos/sales/summary/')])
      .then(([list, totals]) => {
        setSales(list)
        setSummary(totals)
      })
      .catch((e) => setError(e.message))
  }, [sale])

  async function findSale(event) {
    event.preventDefault()
    try {
      setSale(await get(`/pos/sales/${number}/`))
      setError('')
    } catch {
      setError(`Чек №${number} не знайдено`)
    }
  }

  function handleRefunded(refund) {
    setRefunding(false)
    setSale(refund)
  }

  const hasLeft = sale?.lines.some((line) => Number(line.left) > 0)

  return (
    <main className="journal">
      <ShiftPanel shift={shift} waiting={queue.waiting} />
      <h1>Чеки за сьогодні</h1>
      {summary && (
        <div className="summary">
          <p className="card">
            Готівка <strong>{formatMoney(toKopecks(summary.cash))}</strong>
          </p>
          <p className="card">
            Картка <strong>{formatMoney(toKopecks(summary.card))}</strong>
          </p>
        </div>
      )}
      <form className="search" onSubmit={findSale}>
        <input
          type="number"
          min="1"
          aria-label="Номер чека"
          placeholder="Номер чека за будь-який день"
          value={number}
          onChange={(e) => setNumber(e.target.value)}
          required
        />
        <button>Знайти</button>
      </form>
      {error && <p className="error">{error}</p>}
      {sales.length === 0 && <p>Сьогодні чеків ще немає</p>}
      {sales.map((item) => (
        <button
          key={item.id}
          className="card sale-row"
          onClick={() => setSale(item)}
        >
          <span>
            №{item.id} {item.kind === 'refund' && <mark>повернення</mark>}{' '}
            {item.offline && <mark>без зв'язку</mark>}{' '}
            {item.fiscal_status !== 'done' && (
              <mark className={item.fiscal_status}>
                {item.fiscal_status === 'error' ? 'помилка' : 'очікує'}
              </mark>
            )}
          </span>
          <small>
            {new Date(item.created_at).toLocaleTimeString('uk', {
              hour: '2-digit',
              minute: '2-digit',
            })}
            , {item.cashier}
          </small>
          <strong>
            {item.kind === 'refund' && '−'}
            {formatMoney(toKopecks(item.total))}
          </strong>
        </button>
      ))}

      {sale && !refunding && (
        <Receipt sale={sale} closeText="Закрити" onClose={() => setSale(null)}>
          {canRefund && sale.kind === 'sale' && hasLeft && (
            <button onClick={() => setRefunding(true)}>Повернення</button>
          )}
        </Receipt>
      )}
      {sale && refunding && (
        <Refund
          sale={sale}
          onRefunded={handleRefunded}
          onClose={() => setRefunding(false)}
        />
      )}
    </main>
  )
}
