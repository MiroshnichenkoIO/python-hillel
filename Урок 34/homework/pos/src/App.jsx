import { useEffect, useState } from 'react'
import { NavLink, Route, Routes } from 'react-router-dom'
import { NoConnection, get, isLoggedIn, logout } from '@/api.js'
import OpenShift from '@/components/OpenShift.jsx'
import Journal from '@/pages/Journal.jsx'
import Login from '@/pages/Login.jsx'
import Orders from '@/pages/Orders.jsx'
import Sale from '@/pages/Sale.jsx'
import useCart from '@/useCart.js'
import useQueue from '@/useQueue.js'
import useShift from '@/useShift.js'

function loadCashier() {
  return JSON.parse(localStorage.getItem('cashier'))
}

export default function App() {
  const [logged, setLogged] = useState(isLoggedIn())
  const [cashier, setCashier] = useState(loadCashier)
  const [error, setError] = useState('')
  const [warehouseId, setWarehouseId] = useState(
    Number(localStorage.getItem('warehouse')),
  )
  const cart = useCart()
  const queue = useQueue()
  const warehouse = cashier?.warehouses.find((item) => item.id === warehouseId)
  const shift = useShift(warehouse?.id)

  useEffect(() => {
    if (!logged) return
    get('/pos/me/')
      .then((data) => {
        localStorage.setItem('cashier', JSON.stringify(data))
        setCashier(data)
      })
      .catch((e) => {
        if (!(e instanceof NoConnection) || !loadCashier()) setError(e.message)
      })
  }, [logged])

  useEffect(() => {
    if (queue.connected && warehouse) shift.reload()
  }, [queue.connected, warehouse, shift.reload])

  function handleLogout() {
    logout()
    cart.reset()
    setCashier(null)
    setError('')
    setLogged(false)
  }

  function chooseWarehouse(event) {
    localStorage.setItem('warehouse', event.target.value)
    setWarehouseId(Number(event.target.value))
    cart.reset()
  }

  if (!logged) return <Login onLogin={() => setLogged(true)} />
  if (error) {
    return (
      <main className="center">
        <p className="error">{error}</p>
        <button onClick={handleLogout}>Вийти</button>
      </main>
    )
  }
  if (!cashier) return <main className="center">Завантаження…</main>

  function withShift(page) {
    if (!warehouse) {
      return <main className="center">Оберіть магазин угорі, щоб почати</main>
    }
    if (shift.canWork) return page
    if (shift.shift === undefined) {
      return <main className="center">Завантаження…</main>
    }
    return <OpenShift warehouse={warehouse} onOpen={shift.open} />
  }

  return (
    <>
      <header>
        <img src="/pos/favicon.svg" alt="" width="32" />
        <nav>
          <NavLink to="/">Каса</NavLink>
          <NavLink to="/orders">Замовлення</NavLink>
          <NavLink to="/journal">Чеки</NavLink>
        </nav>
        <select
          aria-label="Магазин"
          value={warehouse?.id ?? ''}
          onChange={chooseWarehouse}
        >
          <option value="" disabled>
            Оберіть магазин
          </option>
          {cashier.warehouses.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
        <button
          onClick={handleLogout}
          title={cashier.username}
          disabled={queue.pending > 0}
        >
          Вийти
        </button>
      </header>
      {!queue.connected && (
        <p className="warning" role="status">
          Немає зв'язку з магазином. Продавати можна: чеки відправляться, коли
          з'явиться інтернет
        </p>
      )}
      {queue.waiting > 0 && (
        <p className="warning" role="status">
          Не відправлено чеків: {queue.waiting}
          {queue.failed > 0 && `, з них не прийнято: ${queue.failed}`}
          {queue.failed > 0 && (
            <button onClick={queue.retry}>Відправити ще раз</button>
          )}
        </p>
      )}
      {warehouse && queue.connected && shift.offline && (
        <p className="warning" role="status">
          Сервіс чеків не відповідає. Продавати можна: чеки зареєструються
          пізніше
        </p>
      )}
      <Routes>
        <Route
          path="/"
          element={withShift(
            <Sale
              key={warehouse?.id}
              warehouse={warehouse}
              cashier={cashier.username}
              cart={cart}
              queue={queue}
            />,
          )}
        />
        <Route
          path="/orders"
          element={withShift(
            <Orders key={warehouse?.id} warehouse={warehouse} />,
          )}
        />
        <Route
          path="/journal"
          element={
            <Journal
              canRefund={cashier.can_refund && shift.canWork}
              shift={shift}
              queue={queue}
            />
          }
        />
        <Route
          path="*"
          element={<main className="center">Сторінку не знайдено</main>}
        />
      </Routes>
    </>
  )
}
