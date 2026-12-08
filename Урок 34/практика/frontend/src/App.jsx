import { useState } from 'react'
import { Link, Route, Routes, useNavigate } from 'react-router-dom'
import { isLoggedIn, logout } from '@/api.js'
import BookCreate from '@/pages/BookCreate.jsx'
import BookDetail from '@/pages/BookDetail.jsx'
import BookList from '@/pages/BookList.jsx'
import Login from '@/pages/Login.jsx'

export default function App() {
  const [logged, setLogged] = useState(isLoggedIn())
  const navigate = useNavigate()

  function handleLogout() {
    logout()
    setLogged(false)
    navigate('/')
  }

  return (
    <>
      <nav>
        <Link to="/">Книги</Link>
        {logged && <Link to="/new">Додати книгу</Link>}
        <span className="spacer" />
        {logged
          ? <button onClick={handleLogout}>Вийти</button>
          : <Link to="/login">Увійти</Link>}
      </nav>
      <main>
        <Routes>
          <Route path="/" element={<BookList />} />
          <Route path="/books/:id" element={<BookDetail />} />
          <Route path="/login" element={<Login onLogin={() => setLogged(true)} />} />
          <Route path="/new" element={<BookCreate />} />
          <Route path="*" element={<p>Сторінку не знайдено</p>} />
        </Routes>
      </main>
    </>
  )
}
