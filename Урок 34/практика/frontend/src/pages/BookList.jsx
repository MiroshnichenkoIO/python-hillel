import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { apiFetch, errorText } from '@/api.js'

export default function BookList() {
  const [params, setParams] = useSearchParams()
  const page = Number(params.get('page') ?? 1)
  const author = params.get('author') ?? ''

  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState(author)

  useEffect(() => {
    const query = new URLSearchParams({ page })
    if (author) query.set('author', author)

    apiFetch(`/books/?${query}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(await errorText(r))
        return r.json()
      })
      .then((json) => {
        setData(json)
        setError(null)
      })
      .catch((e) => setError(e.message))
  }, [page, author])

  function handleSearch(event) {
    event.preventDefault()
    setParams(search ? { author: search } : {})
  }

  function goTo(newPage) {
    const next = { page: newPage }
    if (author) next.author = author
    setParams(next)
  }

  return (
    <>
      <h1>Книги</h1>
      <form onSubmit={handleSearch} className="row">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Автор містить…"
        />
        <button>Шукати</button>
      </form>

      {error && <p className="error">{error}</p>}
      {!data && !error && <p>Завантаження…</p>}

      {data && (
        <>
          <p className="muted">Усього: {data.count}</p>
          <table>
            <thead>
              <tr><th>Назва</th><th>Автор</th><th>Ціна</th><th>Зі знижкою</th><th>Власник</th></tr>
            </thead>
            <tbody>
              {data.results.map((b) => (
                <tr key={b.id}>
                  <td><Link to={`/books/${b.id}`}>{b.title}</Link></td>
                  <td>{b.author}</td>
                  <td>{b.price}</td>
                  <td>{b.final_price}</td>
                  <td>{b.owner ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="row">
            <button disabled={!data.previous} onClick={() => goTo(page - 1)}>← Назад</button>
            <span>Сторінка {page}</span>
            <button disabled={!data.next} onClick={() => goTo(page + 1)}>Далі →</button>
          </div>
        </>
      )}
    </>
  )
}
