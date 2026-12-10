import { useEffect, useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { get } from '@/api.js'

const REPEAT = 2000

export default function FiscalStatus({ sale }) {
  const [current, setCurrent] = useState(sale)
  const isWaiting = current.fiscal_status === 'waiting'

  useEffect(() => {
    if (!isWaiting) return
    const timer = setInterval(() => {
      get(`/pos/sales/${sale.id}/`)
        .then(setCurrent)
        .catch(() => {})
    }, REPEAT)
    return () => clearInterval(timer)
  }, [isWaiting, sale.id])

  if (isWaiting) {
    return (
      <p className="note">
        Чек очікує реєстрації. Продаж збережено, можна працювати далі
      </p>
    )
  }
  if (current.fiscal_status === 'error') {
    return (
      <p className="error">Чек не зареєстровано. Повідомте менеджера</p>
    )
  }
  return (
    <div className="fiscal">
      {current.fiscal_url && (
        <a href={current.fiscal_url} target="_blank" rel="noreferrer">
          <QRCodeSVG value={current.fiscal_url} size={132} title="Чек" />
        </a>
      )}
      <p className="note">Фіскальний номер: {current.fiscal_number}</p>
    </div>
  )
}
