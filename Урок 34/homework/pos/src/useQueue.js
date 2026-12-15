import { useCallback, useEffect, useState } from 'react'
import { NoConnection, get, post } from '@/api.js'
import { getQueue, saveQueue } from '@/offline.js'

const REPEAT = 30_000

function currentCashier() {
  return JSON.parse(localStorage.getItem('cashier'))?.username
}

function isMine(sale) {
  return !sale.cashier || sale.cashier === currentCashier()
}

export default function useQueue() {
  const [queue, setQueue] = useState(getQueue)
  const [connected, setConnected] = useState(true)

  const send = useCallback(async () => {
    try {
      const ready = getQueue().filter((sale) => !sale.error && isMine(sale))
      if (ready.length === 0) await get('/pos/me/')
      for (const sale of ready) {
        let error = ''
        try {
          await post('/pos/sales/', sale.data)
        } catch (e) {
          if (e instanceof NoConnection) throw e
          error = e.message
        }
        const rest = getQueue().filter(
          (item) => item.data.key !== sale.data.key,
        )
        saveQueue(error ? [...rest, { ...sale, error }] : rest)
      }
      setConnected(true)
    } catch (e) {
      if (e instanceof NoConnection) setConnected(false)
    }
    setQueue(getQueue())
  }, [])

  useEffect(() => {
    const lost = () => setConnected(false)
    const timer = setInterval(send, REPEAT)
    window.addEventListener('online', send)
    window.addEventListener('offline', lost)
    return () => {
      clearInterval(timer)
      window.removeEventListener('online', send)
      window.removeEventListener('offline', lost)
    }
  }, [send])

  function add(data, cashier) {
    saveQueue([...getQueue(), { data, cashier }])
    setQueue(getQueue())
    setConnected(false)
  }

  function retry() {
    saveQueue(
      getQueue().map((sale) =>
        isMine(sale) ? { data: sale.data, cashier: sale.cashier } : sale,
      ),
    )
    send()
  }

  return {
    connected,
    add,
    send,
    retry,
    waiting: queue.length,
    failed: queue.filter((sale) => sale.error).length,
    pending: queue.filter((sale) => !sale.error && isMine(sale)).length,
  }
}
