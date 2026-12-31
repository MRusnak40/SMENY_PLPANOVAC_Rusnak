import { demoApi } from './demo'

const source = import.meta.env.VITE_DATA_SOURCE || 'demo'
if (!['demo', 'api'].includes(source))
  throw new Error('VITE_DATA_SOURCE must be demo or api.')
export const isDemo = source === 'demo'
const baseUrl = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

function csrfToken() {
  for (const name of ['__Host-shift_csrf', 'shift_csrf']) {
    const cookie = document.cookie
      .split('; ')
      .find((entry) => entry.startsWith(`${name}=`))
    if (cookie) return decodeURIComponent(cookie.slice(name.length + 1))
  }
  return null
}

async function request(path, { method = 'GET', body } = {}) {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 15000)
  try {
    const headers =
      body === undefined
        ? { Accept: 'application/json' }
        : { Accept: 'application/json', 'Content-Type': 'application/json' }
    const csrf = method === 'GET' ? null : csrfToken()
    if (csrf) headers['X-CSRF-Token'] = csrf
    const response = await fetch(`${baseUrl}${path}`, {
      method,
      credentials: 'include',
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    })
    if (!response.ok) {
      const error = await response.json().catch(() => null)
      const failure = new Error(
        typeof error?.detail === 'string'
          ? error.detail
          : `Požadavek selhal (HTTP ${response.status}).`,
      )
      failure.status = response.status
      throw failure
    }
    return response.status === 204 ? undefined : response.json()
  } catch (error) {
    if (error.name === 'AbortError')
      throw new Error('Server neodpověděl včas. Zkus akci znovu.', {
        cause: error,
      })
    if (error instanceof TypeError)
      throw new Error(
        'Backend není dostupný. Zkontroluj jeho adresu a připojení.',
        { cause: error },
      )
    throw error
  } finally {
    clearTimeout(timeout)
  }
}
const post = (path, body) => request(path, { method: 'POST', body })
const httpApi = {
  getCurrentUser: () => request('/auth/me'),
  login: (body) => post('/auth/login', body),
  logout: () => post('/auth/logout'),
  loadWorkspace: () => request('/workspace'),
  saveEmployee: ({ id, ...body }) =>
    request(`/employees${id ? `/${encodeURIComponent(id)}` : ''}`, {
      method: id ? 'PATCH' : 'POST',
      body,
    }),
  saveRequest: ({ id, ...body }) =>
    request(`/requests${id ? `/${encodeURIComponent(id)}` : ''}`, {
      method: id ? 'PATCH' : 'POST',
      body,
    }),
  decideRequest: ({ id, status }) =>
    post(`/requests/${encodeURIComponent(id)}/decision`, { status }),
  submitRequests: () => post('/requests/submit'),
  saveSettings: (body) => request('/settings', { method: 'PUT', body }),
  startGeneration: (body) => post('/generation', body),
  controlGeneration: (body) => post('/generation/control', body),
  publishSchedule: ({ id }) =>
    post(`/schedules/${encodeURIComponent(id)}/publish`),
  updateShift: ({ id, ...body }) =>
    request(`/shifts/${encodeURIComponent(id)}`, { method: 'PATCH', body }),
  findSwapCandidates: ({ shiftId }) =>
    request(`/shifts/${encodeURIComponent(shiftId)}/swap-candidates`),
  createSwap: (body) => post('/swaps', body),
  respondSwap: ({ id, action }) =>
    post(`/swaps/${encodeURIComponent(id)}/respond`, { action }),
}
// API mode never silently falls back to fixtures on a network or server error.
export const api = isDemo ? demoApi : httpApi
