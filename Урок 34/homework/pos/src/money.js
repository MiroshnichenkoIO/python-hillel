export function toKopecks(value) {
  return Math.round(Number(String(value).replace(',', '.')) * 100)
}

export function toAmount(kopecks) {
  return (kopecks / 100).toFixed(2)
}

export function formatMoney(kopecks) {
  const value = (kopecks / 100).toLocaleString('uk', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
  return `${value} ₴`
}

export function getCost(price, quantity) {
  return Math.round((toKopecks(price) * Math.round(quantity * 1000)) / 1000)
}

export function getTotal(lines) {
  return lines.reduce(
    (sum, line) => sum + getCost(line.product.price, line.quantity),
    0,
  )
}
