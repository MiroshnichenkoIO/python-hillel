import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { apiFetch, errorText } from '@/api.js'

export default function BookDetail() {
  const { id } = useParams()
  const [book, setBook] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    apiFetch(`/books/${id}/`)
      .then(async (r) => {
        if (!r.ok) throw new Error(await errorText(r))
        return r.json()
      })
      .then(setBook)
      .catch((e) => setError(e.message))
  }, [id])

  if (error) return <p className="error">{error}</p>
  if (!book) return <p>Завантаження…</p>

  return (
    <>
      <p><Link to="/">← до списку</Link></p>
      <h1>{book.title}</h1>
      <p><b>Автор:</b> {book.author}</p>
      <p><b>Ціна:</b> {book.price}</p>
      <p><b>Категорія:</b> {book.category?.name ?? '—'}</p>
      <p><b>Власник:</b> {book.owner ?? '—'}</p>
      <p><b>Дата публікації:</b> {new Date(book.published_date).toLocaleDateString('uk-UA')}</p>
      {book.description && <p>{book.description}</p>}

      <h2>Відгуки ({book.reviews.length})</h2>
      {book.reviews.length === 0 && <p className="muted">Відгуків немає</p>}
      <ul>
        {book.reviews.map((r) => (
          <li key={r.id}><b>{r.author_name}</b> ({r.rating}/5): {r.text}</li>
        ))}
      </ul>
    </>
  )
}
