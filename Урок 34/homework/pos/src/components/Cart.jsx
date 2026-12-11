import Quantity from '@/components/Quantity.jsx'
import { formatMoney, getCost, getTotal } from '@/money.js'

export default function Cart({ cart, open, onClose, onHold, onPay }) {
  return (
    <aside className={open ? 'card cart open' : 'card cart'}>
      <div className="row">
        <h2>Чек</h2>
        <button className="only-phone" onClick={onClose}>
          До товарів
        </button>
      </div>
      {cart.lines.length === 0 && <p>Відскануйте або оберіть товар</p>}
      <ul>
        {cart.lines.map(({ product, quantity }) => (
          <li key={product.id}>
            <span>{product.name}</span>
            <div className="row">
              <Quantity
                value={quantity}
                max={product.is_service ? Infinity : Number(product.stock)}
                isWeight={product.is_weight}
                onChange={(value) => cart.setQuantity(product, value)}
              />
              <strong>{formatMoney(getCost(product.price, quantity))}</strong>
              <button
                aria-label={`Прибрати ${product.name}`}
                onClick={() => cart.setQuantity(product, 0)}
              >
                ×
              </button>
            </div>
          </li>
        ))}
      </ul>
      {cart.lines.length > 0 && (
        <>
          <p className="row total">
            Разом <strong>{formatMoney(getTotal(cart.lines))}</strong>
          </p>
          <div className="row">
            <button onClick={cart.clear}>Очистити</button>
            <button onClick={onHold}>Відкласти</button>
            <button className="primary" onClick={onPay}>
              До оплати
            </button>
          </div>
        </>
      )}
    </aside>
  )
}
