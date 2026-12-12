const JSON_HEADERS = {
  'Content-Type': 'application/json',
  'Accept-Language': 'uk',
}

export function isLoggedIn() {
  return Boolean(localStorage.getItem('access'))
}

export function logout() {
  localStorage.removeItem('access')
  localStorage.removeItem('refresh')
  localStorage.removeItem('cashier')
}

const SERVER_DOWN = [502, 504]

export class NoConnection extends Error {
  constructor() {
    super("Немає зв'язку з магазином. Спробуйте ще раз")
  }
}

async function send(path, options = {}) {
  let response
  try {
    response = await fetch(`/api${path}`, options)
  } catch {
    throw new NoConnection()
  }
  if (SERVER_DOWN.includes(response.status)) throw new NoConnection()
  return response
}

function firstMessage(data) {
  while (data && typeof data === 'object') {
    data = data.detail ?? Object.values(data).find((item) => firstMessage(item))
  }
  return data
}

async function readError(response) {
  try {
    return firstMessage(await response.json()) || `Помилка ${response.status}`
  } catch {
    return `Помилка ${response.status}`
  }
}

export async function login(username, password) {
  const response = await send('/token/', {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify({ username, password }),
  })
  if (response.status === 401) throw new Error('Невірний логін або пароль')
  if (!response.ok) throw new Error(await readError(response))
  const { access, refresh } = await response.json()
  localStorage.setItem('access', access)
  localStorage.setItem('refresh', refresh)
}

async function refreshToken() {
  const response = await send('/token/refresh/', {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify({ refresh: localStorage.getItem('refresh') }),
  })
  if (!response.ok) return false
  localStorage.setItem('access', (await response.json()).access)
  return true
}

function sendWithToken(path, options) {
  const token = localStorage.getItem('access')
  const headers = { ...JSON_HEADERS, Authorization: `Bearer ${token}` }
  return send(path, { ...options, headers })
}

async function request(path, options) {
  let response = await sendWithToken(path, options)
  if (response.status === 401) {
    if (!(await refreshToken())) {
      logout()
      window.location.reload()
      throw new Error('Увійдіть ще раз')
    }
    response = await sendWithToken(path, options)
  }
  if (!response.ok) throw new Error(await readError(response))
  return response.json()
}

export function get(path, params = {}) {
  return request(`${path}?${new URLSearchParams(params)}`)
}

export function post(path, data) {
  return request(path, { method: 'POST', body: JSON.stringify(data) })
}
