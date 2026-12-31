import { demoApi } from './demo'
import { createHttpClient } from './http'

const source = import.meta.env.VITE_DATA_SOURCE || 'demo'
if (!['demo', 'api'].includes(source))
  throw new Error('VITE_DATA_SOURCE must be demo or api.')
export const isDemo = source === 'demo'
const baseUrl = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

const request = createHttpClient(baseUrl)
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
  selectPlanningPeriod: (body) => request('/planning', { method: 'PUT', body }),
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
