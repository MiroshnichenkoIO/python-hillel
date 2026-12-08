import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiFetch, errorText } from '@/api.js'

const EMPTY = { title: '', author: '', price: '', published_date: '', description: '' }

export default function BookCreate() {
  const [form, setForm] = useState(EMPTY)
  const [error, setError] = useState(null)
  const navigate = useNavigate()

  function change(event) {
    setForm({ ...form, [event.target.name]: event.target.value })
  }

  async function handleSubmit(event) {
    event.preventDefault()
    const r = await apiFetch('/books/', {
      method: 'POST',
      body: JSON.stringify({
        ...form,
        published_date: `${form.published_date}T00:00:00Z`,
      }),
    })
    if (!r.ok) {
      setError(r.status === 401 ? 'Потрібно увійти' : await errorText(r))
      return
    }
    const book = await r.json()
    navigate(`/books/${book.id}`)
  }

  return (
    <form onSubmit={handleSubmit} className="form">
      <h1>Нова книга</h1>
      <input name="title" value={form.title} onChange={change} placeholder="Назва" required />
      <input name="author" value={form.author} onChange={change} placeholder="Автор" required />
      <input name="price" type="number" step="0.01" value={form.price} onChange={change} placeholder="Ціна" required />
      <input name="published_date" type="date" value={form.published_date} onChange={change} required />
      <textarea name="description" value={form.description} onChange={change} placeholder="Опис" />
      <button>Зберегти</button>
      {error && <p className="error">{error}</p>}
    </form>
  )
}
