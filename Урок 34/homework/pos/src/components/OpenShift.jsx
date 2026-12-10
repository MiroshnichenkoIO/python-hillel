import { useState } from 'react'

export default function OpenShift({ warehouse, onOpen }) {
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function handleClick() {
    setSaving(true)
    setError('')
    try {
      await onOpen()
    } catch (e) {
      setError(e.message)
      setSaving(false)
    }
  }

  return (
    <main className="center">
      <h1>Зміну закрито</h1>
      <p>{warehouse.name}</p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <button className="primary" onClick={handleClick} disabled={saving}>
        {saving ? 'Відкриваємо…' : 'Відкрити зміну'}
      </button>
    </main>
  )
}
