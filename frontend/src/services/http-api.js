// operace frontendu prirazene k rozhrani fastapi.
export function createApi(request) { // zde prirazuji operacim obrazovek HTTP metodu a cestu; samotne odeslani resi http.js.
  const post = (path, body) => request(path, { method: 'POST', body })
  return {
    getLoginAccounts: () => request('/auth/accounts'),
    saveLoginAccountPassword: (body) => post('/auth/accounts/password', body),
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
    selectPlanningPeriod: (body) =>
      request('/planning', { method: 'PUT', body }),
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
}
