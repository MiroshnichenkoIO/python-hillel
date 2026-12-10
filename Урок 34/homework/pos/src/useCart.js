import { useEffect, useState } from 'react'

function newCart(lines = []) {
  return { key: crypto.randomUUID(), lines }
}

function loadCart() {
  return JSON.parse(localStorage.getItem('cart')) ?? newCart()
}

export default function useCart() {
  const [cart, setCart] = useState(loadCart)

  useEffect(() => {
    localStorage.setItem('cart', JSON.stringify(cart))
  }, [cart])

  function setQuantity(product, quantity) {
    const lines = cart.lines.map((line) =>
      line.product.id === product.id ? { ...line, quantity } : line,
    )
    setCart(newCart(lines.filter((line) => line.quantity > 0)))
  }

  function add(product) {
    const line = cart.lines.find((item) => item.product.id === product.id)
    const quantity = (line?.quantity ?? 0) + 1
    if (!product.is_service && quantity > Number(product.stock)) {
      throw new Error(`На складі лише ${Number(product.stock)} ${product.unit}`)
    }
    if (line) setQuantity(product, quantity)
    else setCart(newCart([...cart.lines, { product, quantity }]))
  }

  function clear() {
    setCart(newCart())
  }

  return { ...cart, add, setQuantity, clear }
}
