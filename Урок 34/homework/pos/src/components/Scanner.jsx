import { useEffect, useRef, useState } from 'react'
import Modal from '@/components/Modal.jsx'

export default function Scanner({ onCode, onClose }) {
  const [error, setError] = useState('')
  const handleCode = useRef(onCode)

  useEffect(() => {
    let active = true
    let scanner

    async function start() {
      const { Html5Qrcode } = await import('html5-qrcode')
      if (!active) return
      scanner = new Html5Qrcode('camera')
      await scanner.start(
        { facingMode: 'environment' },
        { fps: 10, qrbox: { width: 260, height: 140 } },
        (code) => {
          if (!active) return
          active = false
          handleCode.current(code)
        },
        () => {},
      )
      if (!active) await scanner.stop()
    }

    start().catch(() => {
      if (active) setError('Камера недоступна. Введіть штрихкод у пошук')
    })
    return () => {
      active = false
      if (scanner?.isScanning) scanner.stop()
    }
  }, [])

  return (
    <Modal title="Наведіть на штрихкод" onClose={onClose}>
      <div id="camera" />
      {error && <p className="error">{error}</p>}
      <button onClick={onClose}>Закрити</button>
    </Modal>
  )
}
