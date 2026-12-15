import { useEffect, useState } from 'react'
import { get, post } from '@/api.js'
import Order from '@/components/Order.jsx'
import Payment from '@/components/Payment.jsx'
import Receipt from '@/components/Receipt.jsx'
import { formatMoney, toKopecks } from '@/money.js'

function getMark(order) {
  if (order.problem) return ['error', 'проблема']
  return order.paid ? ['waiting', 'оплачено'] : ['', 'до сплати']
}

export default function Orders({ warehouse }) {
  const [orders, setOrders] = useState(null)
  const [search, setSearch] = useState('')
  const [order, setOrder] = useState(null)
  const [payKey, setPayKey] = useState('')
  const [receipt, setReceipt] = useState(null)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    if (order) return
    get('/pos/orders/', { warehouse: warehouse.id })
      .then((data) => {
        setOrders(data)
        setError('')
      })
      .catch((e) => setError(e.message))
  }, [order, warehouse.id])

  const text = search.trim().toLowerCase()
  const found = (orders ?? []).filter(
    ({ id, first_name, last_name }) =>
      String(id).startsWith(text) ||
      `${first_name} ${last_name}`.toLowerCase().includes(text),
  )

  function openOrder(item) {
    setMessage('')
    setOrder(item)
  }

  function orderUrl(action) {
    return `/pos/orders/${order.id}/${action}/?warehouse=${warehouse.id}`
  }

  async function pay(payments, change) {
    const sale = await post(orderUrl('pay'), {
      key: payKey,
      payments,
    })
    setPayKey('')
    setOrder(null)
    setReceipt({ ...sale, change })
  }

  async function issue() {
    await post(orderUrl('issue'))
    setMessage(`Замовлення №${order.id} видано`)
    setOrder(null)
  }

  return (
    <main className="journal">
      <h1>Замовлення з сайту</h1>
      <input
        type="search"
        aria-label="Пошук замовлення"
        placeholder="Номер замовлення або прізвище"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      {error && <p className="error">{error}</p>}
      {message && <p role="status">{message}</p>}
      {orders && found.length === 0 && <p>Замовлень для видачі немає</p>}
      {found.map((item) => {
        const [type, mark] = getMark(item)
        return (
          <button
            key={item.id}
            className="card sale-row"
            onClick={() => openOrder(item)}
          >
            <span>
              №{item.id} <mark className={type}>{mark}</mark>
            </span>
            <small>
              {item.first_name} {item.last_name}
            </small>
            <strong>{formatMoney(toKopecks(item.total))}</strong>
          </button>
        )
      })}

      {order && !payKey && (
        <Order
          order={order}
          onPay={() => setPayKey(crypto.randomUUID())}
          onIssue={issue}
          onClose={() => setOrder(null)}
        />
      )}
      {order && payKey && (
        <Payment
          total={toKopecks(order.total)}
          startMethod={order.payment}
          onPay={pay}
          onClose={() => setPayKey('')}
        />
      )}
      {receipt && (
        <Receipt
          sale={receipt}
          closeText="Готово"
          onClose={() => setReceipt(null)}
        />
      )}
    </main>
  )
}
