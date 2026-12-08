import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { login } from '@/api.js'

export default function Login({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const navigate = useNavigate()

  async function handleSubmit(event) {
    event.preventDefault()
    try {
      await login(username, password)
      onLogin()
      navigate('/')
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="form">
      <h1>Вхід</h1>
      <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="Логін" />
      <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Пароль" />
      <button>Увійти</button>
      {error && <p className="error">{error}</p>}
    </form>
  )
}
