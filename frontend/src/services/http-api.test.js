import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createApi } from './http-api.js'

test('all frontend operations call their corresponding FastAPI endpoint', async () => {
  const calls = []
  const response = { fromBackend: true }
  const api = createApi(async (path, options = {}) => {
    calls.push({ path, method: options.method || 'GET', body: options.body })
    return response
  })
  const cases = [
    ['getLoginAccounts', undefined, '/auth/accounts', 'GET', undefined],
    [
      'saveLoginAccountPassword',
      { email: 'test@example.com', password: 'test-password' },
      '/auth/accounts/password',
      'POST',
      { email: 'test@example.com', password: 'test-password' },
    ],
    ['getCurrentUser', undefined, '/auth/me', 'GET', undefined],
    [
      'login',
      { email: 'test@example.com', password: 'test-password' },
      '/auth/login',
      'POST',
      { email: 'test@example.com', password: 'test-password' },
    ],
    ['logout', undefined, '/auth/logout', 'POST', undefined],
    ['loadWorkspace', undefined, '/workspace', 'GET', undefined],
    [
      'saveEmployee',
      { name: 'Test' },
      '/employees',
      'POST',
      { name: 'Test' },
    ],
    [
      'saveEmployee',
      { id: '2', active: false },
      '/employees/2',
      'PATCH',
      { active: false },
    ],
    [
      'saveRequest',
      { type: 'Dovolená' },
      '/requests',
      'POST',
      { type: 'Dovolená' },
    ],
    [
      'saveRequest',
      { id: '3', status: 'draft' },
      '/requests/3',
      'PATCH',
      { status: 'draft' },
    ],
    [
      'decideRequest',
      { id: '3', status: 'approved' },
      '/requests/3/decision',
      'POST',
      { status: 'approved' },
    ],
    ['submitRequests', undefined, '/requests/submit', 'POST', undefined],
    [
      'saveSettings',
      { cutoffDays: 7 },
      '/settings',
      'PUT',
      { cutoffDays: 7 },
    ],
    [
      'selectPlanningPeriod',
      { month: '2027-02' },
      '/planning',
      'PUT',
      { month: '2027-02' },
    ],
    [
      'startGeneration',
      { mode: 'LIMIT', limit: 1 },
      '/generation',
      'POST',
      { mode: 'LIMIT', limit: 1 },
    ],
    [
      'controlGeneration',
      { action: 'pause' },
      '/generation/control',
      'POST',
      { action: 'pause' },
    ],
    [
      'publishSchedule',
      { id: '4' },
      '/schedules/4/publish',
      'POST',
      undefined,
    ],
    [
      'updateShift',
      { id: '5', employeeIds: ['2'] },
      '/shifts/5',
      'PATCH',
      { employeeIds: ['2'] },
    ],
    [
      'findSwapCandidates',
      { shiftId: '5' },
      '/shifts/5/swap-candidates',
      'GET',
      undefined,
    ],
    [
      'createSwap',
      { offeredShiftId: '5', candidates: [] },
      '/swaps',
      'POST',
      { offeredShiftId: '5', candidates: [] },
    ],
    [
      'respondSwap',
      { id: '6', action: 'accept' },
      '/swaps/6/respond',
      'POST',
      { action: 'accept' },
    ],
  ]
  for (const [operation, payload, path, method, body] of cases) {
    assert.equal(await api[operation](payload), response, operation)
    assert.deepEqual(calls.at(-1), { path, method, body }, operation)
  }
  assert.equal(
    new Set(cases.map(([operation]) => operation)).size,
    Object.keys(api).length,
  )
})

test('workspace errors propagate without substituting demo data', async () => {
  const failure = Object.assign(new Error('Workspace not implemented'), {
    status: 501,
  })
  const api = createApi(async () => {
    throw failure
  })
  await assert.rejects(api.loadWorkspace(), (error) => error === failure)
})

test('record identifiers are encoded and never sent as mutable body fields', async () => {
  const calls = []
  const api = createApi(async (path, options) => {
    calls.push({ path, options })
  })
  await api.saveEmployee({ id: '1/2', name: 'Test' })
  assert.equal(calls[0].path, '/employees/1%2F2')
  assert.deepEqual(calls[0].options.body, { name: 'Test' })
})
