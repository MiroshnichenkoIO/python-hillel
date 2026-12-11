import { useEffect, useRef, useState } from 'react'
import { get, post } from '@/api.js'
import Cart from '@/components/Cart.jsx'
import Payment from '@/components/Payment.jsx'
import Receipt from '@/components/Receipt.jsx'
import Scanner from '@/components/Scanner.jsx'
import { formatMoney, getTotal, toKopecks } from '@/money.js'

export default function Sale({ warehouse, cart }) {
  const [search, setSearch] = useState('')
  const [products, setProducts] = useState([])
  const [message, setMessage] = useState('')
  const [scanning, setScanning] = useState(false)
  const [cartOpen, setCartOpen] = useState(false)
  const [paying, setPaying] = useState(false)
  const [receipt, setReceipt] = useState(null)
  const searchInput = useRef(null)

  useEffect(() => {
    let active = true
    const timer = setTimeout(() => {
      get('/pos/products/', { warehouse: warehouse.id, search })
        .then((data) => active && setProducts(data))
        .catch((e) => active && setMessage(e.message))
    }, 300)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [search, warehouse.id, receipt])

  function focusSearch() {
    const hasMouse = window.matchMedia('(pointer: fine)').matches
    if (hasMouse) searchInput.current.focus()
  }

  useEffect(() => {
    if (!receipt) focusSearch()
  }, [receipt])

  function addProduct(product) {
    focusSearch()
    try {
      cart.add(product)
      setMessage('')
    } catch (e) {
      setMessage(e.message)
    }
  }

  async function addBarcode(barcode) {
    setScanning(false)
    try {
      const params = { warehouse: warehouse.id, barcode }
      const [product] = await get('/pos/products/', params)
      if (product) addProduct(product)
      else setMessage(`Не знайдено штрихкод ${barcode}`)
    } catch (e) {
      setMessage(e.message)
    }
  }

  function handleSubmit(event) {
    event.preventDefault()
    const code = searchInput.current.value.trim()
    if (/^\d{8,}$/.test(code)) {
      setSearch('')
      addBarcode(code)
    }
  }

  function hold() {
    cart.hold()
    setCartOpen(false)
  }

  async function pay(payments, change) {
    const sale = await post('/pos/sales/', {
      key: cart.key,
      warehouse: warehouse.id,
      lines: cart.lines.map(({ product, quantity }) => ({
        product: product.id,
        quantity: quantity.toFixed(3),
      })),
      payments,
    })
    cart.clear()
    setPaying(false)
    setCartOpen(false)
    setReceipt({ ...sale, change })
  }

  return (
    <main className="sale">
      <section>
        <form className="search" onSubmit={handleSubmit}>
          <input
            ref={searchInput}
            type="search"
            aria-label="Пошук товару"
            placeholder="Назва, код або штрихкод"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button type="button" onClick={() => setScanning(true)}>
            Камера
          </button>
        </form>
        {message && (
          <p className="error" role="alert">
            {message}
          </p>
        )}
        {cart.lines.length === 0 &&
          cart.held.map((item) => (
            <button
              key={item.key}
              className="held"
              onClick={() => cart.restore(item)}
            >
              <span>Відкладений чек: {item.lines[0].product.name}</span>
              <strong>{formatMoney(getTotal(item.lines))}</strong>
            </button>
          ))}
        <div className="products">
          {products.map((product) => (
            <button
              key={product.id}
              className="card product"
              onClick={() => addProduct(product)}
              disabled={!product.is_service && Number(product.stock) <= 0}
            >
              {product.image_src && (
                <img src={product.image_src} alt="" loading="lazy" />
              )}
              <span>{product.name}</span>
              <strong>{formatMoney(toKopecks(product.price))}</strong>
              {!product.is_service && (
                <small>
                  Залишок: {Number(product.stock)} {product.unit}
                </small>
              )}
            </button>
          ))}
        </div>
        {products.length === 0 && <p>Нічого не знайдено</p>}
      </section>

      <Cart
        cart={cart}
        open={cartOpen}
        onClose={() => setCartOpen(false)}
        onHold={hold}
        onPay={() => setPaying(true)}
      />
      {cart.lines.length > 0 && (
        <button className="primary cart-bar" onClick={() => setCartOpen(true)}>
          <span>Чек: {cart.lines.length} поз.</span>
          <strong>{formatMoney(getTotal(cart.lines))}</strong>
        </button>
      )}

      {scanning && (
        <Scanner onCode={addBarcode} onClose={() => setScanning(false)} />
      )}
      {paying && (
        <Payment
          total={getTotal(cart.lines)}
          onPay={pay}
          onClose={() => setPaying(false)}
        />
      )}
      {receipt && (
        <Receipt
          sale={receipt}
          closeText="Новий чек"
          onClose={() => setReceipt(null)}
        />
      )}
    </main>
  )
}
