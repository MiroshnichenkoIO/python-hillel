import FiscalStatus from '@/components/FiscalStatus.jsx'
import Modal from '@/components/Modal.jsx'
import { formatMoney, toKopecks } from '@/money.js'

const METHODS = { cash: 'Готівка', card: 'Картка' }

export default function Receipt({ sale, closeText, onClose, children }) {
  const title = sale.kind === 'refund' ? 'Повернення' : 'Чек'
  const number = sale.id ? `№${sale.id}` : 'без звʼязку'

  return (
    <Modal title={`${title} ${number}`} onClose={onClose}>
      <div className="receipt">
        <p>
          {sale.warehouse}
          <br />
          {new Date(sale.created_at).toLocaleString('uk')}, {sale.cashier}
          {sale.offline && (
            <>
              <br />
              Продано без зв'язку
            </>
          )}
          {sale.order && (
            <>
              <br />
              Замовлення №{sale.order}
            </>
          )}
          {sale.original && (
            <>
              <br />
              до чека №{sale.original}
            </>
          )}
        </p>
        <ul>
          {sale.lines.map((line) => (
            <li key={line.id}>
              <span>{line.name}</span>
              <div className="row">
                <small>
                  {Number(line.quantity)} {line.unit} ×{' '}
                  {formatMoney(toKopecks(line.price))}
                </small>
                <span>{formatMoney(toKopecks(line.cost))}</span>
              </div>
            </li>
          ))}
        </ul>
        <p className="row total">
          Разом <strong>{formatMoney(toKopecks(sale.total))}</strong>
        </p>
        {sale.payments.map((payment) => (
          <p className="row" key={payment.method}>
            {METHODS[payment.method]}
            <span>{formatMoney(toKopecks(payment.amount))}</span>
          </p>
        ))}
        {sale.change > 0 && (
          <p className="row change">
            Решта <strong>{formatMoney(sale.change)}</strong>
          </p>
        )}
        {sale.id ? (
          <FiscalStatus key={sale.id} sale={sale} />
        ) : (
          <p className="note">
            Продаж збережено на касі. Чек відправиться в магазин і
            зареєструється, коли з'явиться інтернет
          </p>
        )}
        <p className="note">Навчальний чек. Не є розрахунковим документом</p>
      </div>
      <div className="row no-print">
        {children}
        <button onClick={() => window.print()}>Друк</button>
        <button className="primary" onClick={onClose}>
          {closeText}
        </button>
      </div>
    </Modal>
  )
}
