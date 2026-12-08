const API = import.meta.env.VITE_API_URL

export function isLoggedIn() {
  return Boolean(localStorage.getItem('access'))
}

export function logout() {
  localStorage.removeItem('access')
  localStorage.removeItem('refresh')
}

export async function login(username, password) {
  const r = await fetch(`${API}/token/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  if (!r.ok) throw new Error('Невірний логін або пароль')
  const { access, refresh } = await r.json()
  localStorage.setItem('access', access)
  localStorage.setItem('refresh', refresh)
}

async function refreshToken() {
  const refresh = localStorage.getItem('refresh')
  if (!refresh) return false
  const r = await fetch(`${API}/token/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh }),
  })
  if (!r.ok) {
    logout()
    return false
  }
  localStorage.setItem('access', (await r.json()).access)
  return true
}

export async function apiFetch(path, options = {}) {
  const send = () => {
    const headers = { 'Content-Type': 'application/json', ...options.headers }
    const access = localStorage.getItem('access')
    if (access) headers.Authorization = `Bearer ${access}`
    return fetch(`${API}${path}`, { ...options, headers })
  }

  let r = await send()
  if (r.status === 401 && (await refreshToken())) {
    r = await send()
  }
  return r
}

export async function errorText(r) {
  if (r.status === 429) return 'Забагато запитів (тротлінг DRF), зачекайте хвилину'
  try {
    const data = await r.json()
    return data.detail ?? JSON.stringify(data)
  } catch {
    return `HTTP ${r.status}`
  }
}
