import { useEffect, useState } from 'react'
import { NavLink, Route, Routes } from 'react-router-dom'
import { get, isLoggedIn, logout } from '@/api.js'
import OpenShift from '@/components/OpenShift.jsx'
import Journal from '@/pages/Journal.jsx'
import Login from '@/pages/Login.jsx'
import Orders from '@/pages/Orders.jsx'
import Sale from '@/pages/Sale.jsx'
import useCart from '@/useCart.js'
import useShift from '@/useShift.js'

export default function App() {
  const [logged, setLogged] = useState(isLoggedIn())
  const [cashier, setCashier] = useState(null)
  const [error, setError] = useState('')
  const [warehouseId, setWarehouseId] = useState(
    Number(localStorage.getItem('warehouse')),
  )
  const cart = useCart()
  const warehouse = cashier?.warehouses.find((item) => item.id === warehouseId)
  const shift = useShift(warehouse?.id)

  useEffect(() => {
    if (!logged) return
    get('/pos/me/')
      .then(setCashier)
      .catch((e) => setError(e.message))
  }, [logged])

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
        <button onClick={handleLogout} title={cashier.username}>
          Вийти
        </button>
      </header>
      {warehouse && shift.offline && (
        <p className="warning" role="status">
          Сервіс чеків не відповідає. Продавати можна: чеки зареєструються
          пізніше
        </p>
      )}
      <Routes>
        <Route
          path="/"
          element={withShift(
            <Sale key={warehouse?.id} warehouse={warehouse} cart={cart} />,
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
            <Journal canRefund={cashier.can_refund && shift.canWork} shift={shift} />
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
