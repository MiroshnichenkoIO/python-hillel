import { useCallback, useEffect, useState } from 'react'
import { get, post } from '@/api.js'

const REPEAT = 60_000

export default function useShift(warehouseId) {
  const [shift, setShift] = useState(undefined)
  const [offline, setOffline] = useState(false)

  const reload = useCallback(async () => {
    try {
      const register = await get('/pos/shift/', { warehouse: warehouseId })
      setShift(register.shift)
      setOffline(false)
    } catch {
      setOffline(true)
    }
  }, [warehouseId])

  useEffect(() => {
    if (!warehouseId) return
    setShift(undefined)
    reload()
    const timer = setInterval(reload, REPEAT)
    return () => clearInterval(timer)
  }, [warehouseId, reload])

  async function open() {
    setShift(await post('/pos/shift/open/', { warehouse: warehouseId }))
  }

  async function close() {
    const report = await post('/pos/shift/close/', { warehouse: warehouseId })
    setShift(null)
    return report
  }

  async function moveCash(data) {
    setShift(
      await post('/pos/shift/cash/', { warehouse: warehouseId, ...data }),
    )
  }

  return {
    shift,
    offline,
    reload,
    open,
    close,
    moveCash,
    canWork: offline || Boolean(shift),
  }
}
