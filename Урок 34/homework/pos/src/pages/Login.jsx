import { useState } from 'react'
import { login } from '@/api.js'

export default function Login({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    try {
      await login(username, password)
      onLogin()
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <main className="center">
      <form onSubmit={handleSubmit} className="card login">
        <img src="/pos/favicon.svg" alt="" width="64" />
        <h1>Каса</h1>
        <label>
          Логін
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            autoCapitalize="none"
            required
          />
        </label>
        <label>
          Пароль
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        {error && <p className="error">{error}</p>}
        <button className="primary">Увійти</button>
      </form>
    </main>
  )
}
