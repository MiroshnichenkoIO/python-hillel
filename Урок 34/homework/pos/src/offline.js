const LIMIT = 30

function read(name, empty) {
  return JSON.parse(localStorage.getItem(name)) ?? empty
}

function write(name, value) {
  localStorage.setItem(name, JSON.stringify(value))
}

export function saveCatalog(warehouseId, products) {
  write(`catalog:${warehouseId}`, products)
}

export function searchCatalog(warehouseId, { search = '', barcode }) {
  const products = read(`catalog:${warehouseId}`, [])
  if (barcode) {
    return products.filter((product) => product.barcodes.includes(barcode))
  }
  const text = search.toLowerCase()
  return products
    .filter(
      (product) =>
        product.name.toLowerCase().includes(text) ||
        product.code.includes(search),
    )
    .slice(0, LIMIT)
}

export function takeFromCatalog(warehouseId, lines) {
  const products = read(`catalog:${warehouseId}`, [])
  for (const { product, quantity } of lines) {
    const saved = products.find((item) => item.id === product.id)
    if (saved) saved.stock = String(Number(saved.stock) - quantity)
  }
  saveCatalog(warehouseId, products)
}

export function getQueue() {
  return read('queue', [])
}

export function saveQueue(queue) {
  write('queue', queue)
}
