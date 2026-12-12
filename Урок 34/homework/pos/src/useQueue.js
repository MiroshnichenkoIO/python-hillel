import { useCallback, useEffect, useState } from 'react'
import { NoConnection, get, post } from '@/api.js'
import { getQueue, saveQueue } from '@/offline.js'

const REPEAT = 30_000

export default function useQueue() {
  const [queue, setQueue] = useState(getQueue)
  const [connected, setConnected] = useState(true)

  const send = useCallback(async () => {
    try {
      if (getQueue().length === 0) await get('/pos/me/')
      for (const sale of getQueue()) {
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

  function add(data) {
    saveQueue([...getQueue(), { data }])
    setQueue(getQueue())
    setConnected(false)
  }

  return {
    connected,
    add,
    send,
    waiting: queue.length,
    failed: queue.filter((sale) => sale.error).length,
  }
}
