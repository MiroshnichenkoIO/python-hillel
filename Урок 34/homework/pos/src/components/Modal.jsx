import { useEffect, useRef } from 'react'

export default function Modal({ title, onClose, children }) {
  const dialog = useRef(null)

  useEffect(() => {
    const element = dialog.current
    element.showModal()
    element.focus()
    return () => element.close()
  }, [])

  function handleCancel(event) {
    event.preventDefault()
    onClose()
  }

  return (
    <dialog
      ref={dialog}
      className="card"
      tabIndex={-1}
      onCancel={handleCancel}
    >
      <h2>{title}</h2>
      {children}
    </dialog>
  )
}
