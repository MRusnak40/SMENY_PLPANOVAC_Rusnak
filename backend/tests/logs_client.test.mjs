import assert from 'node:assert/strict'
import { afterEach, beforeEach, test } from 'node:test'
import { createLogClient, setupLogPage } from '../web/logs/app.mjs'

const originals = new Map(
  ['document', 'navigator', 'fetch', 'setTimeout', 'clearTimeout'].map(
    (name) => [name, Object.getOwnPropertyDescriptor(globalThis, name)],
  ),
)
const replace = (name, value) =>
  Object.defineProperty(globalThis, name, {
    value,
    writable: true,
    configurable: true,
  })
const json = (status, data = {}) =>
  new Response(status === 204 ? null : JSON.stringify(data), { status })
const flush = () => new Promise((resolve) => setImmediate(resolve))

beforeEach(() => {
  replace('document', {
    cookie: 'shift_csrf=old-csrf',
    getElementById: () => null,
  })
  replace('navigator', {})
})
afterEach(() => {
  for (const [name, descriptor] of originals) {
    if (descriptor) Object.defineProperty(globalThis, name, descriptor)
    else delete globalThis[name]
  }
})

test('parallel log polls refresh once and use cookies without exposing tokens', async () => {
  const calls = []
  replace('fetch', async (url, options) => {
    calls.push(url)
    assert.equal(options.credentials, 'include')
    if (url.endsWith('/auth/refresh')) {
      assert.equal(options.headers['X-CSRF-Token'], 'old-csrf')
      await flush()
      document.cookie = 'shift_csrf=new-csrf'
      return json(200, { role: 'admin' })
    }
    return json(document.cookie.includes('new-csrf') ? 200 : 401)
  })
  const request = createLogClient()
  await Promise.all([request('/logs'), request('/logs')])
  assert.equal(calls.filter((url) => url.endsWith('/auth/refresh')).length, 1)
})

test('login failure never refreshes and failed refresh is not retried indefinitely', async () => {
  const calls = []
  replace('fetch', async (url) => {
    calls.push(url)
    return json(401)
  })
  const request = createLogClient()
  await assert.rejects(
    request('/auth/login', {
      method: 'POST',
      body: { email: 'test@example.com', password: 'test-password' },
    }),
    { status: 401 },
  )
  assert.deepEqual(calls, ['/api/auth/login'])
  calls.length = 0
  await assert.rejects(request('/logs'), { status: 401 })
  assert.deepEqual(calls, ['/api/logs', '/api/auth/refresh'])
})

test('refresh shares the existing cross-tab lock and notices another tab rotation', async () => {
  replace('navigator', {
    locks: {
      request: async (name, callback) => {
        assert.equal(name, 'shift-auth-refresh')
        document.cookie = 'shift_csrf=from-another-tab'
        return callback()
      },
    },
  })
  const calls = []
  replace('fetch', async (url) => {
    calls.push(url)
    return json(calls.length === 1 ? 401 : 200)
  })
  await createLogClient()('/logs')
  assert.deepEqual(calls, ['/api/logs', '/api/logs'])
})

test('page inserts log text safely, polls again, and clears output after access is revoked', async () => {
  const nodes = new Map()
  for (const id of [
    'status',
    'error',
    'viewer',
    'output',
    'login',
    'login-form',
    'submit',
    'email',
    'password',
    'scroll',
    'pause',
    'clear',
    'logout',
  ]) {
    nodes.set(id, {
      hidden: true,
      textContent: '',
      checked: true,
      scrollHeight: 100,
      addEventListener() {},
    })
  }
  document.getElementById = (id) => nodes.get(id)
  const timers = new Map()
  let nextTimer = 0
  replace('setTimeout', (callback, delay) => {
    const id = ++nextTimer
    timers.set(id, { callback, delay })
    return id
  })
  replace('clearTimeout', (id) => timers.delete(id))
  let revoked = false
  replace('fetch', async (url) =>
    url.endsWith('/auth/me')
      ? json(200, { role: 'admin' })
      : revoked
        ? json(403)
        : json(200, {
            entries: [
              { file: 'backend-1.log', text: '<img src=x onerror=alert(1)>' },
            ],
            files: 1,
            truncated: false,
            unavailable: 0,
          }),
  )
  setupLogPage()
  await flush()
  assert.equal(nodes.get('viewer').hidden, false)
  assert.ok(
    nodes.get('output').textContent.includes('<img src=x onerror=alert(1)>'),
  )
  assert.equal('innerHTML' in nodes.get('output'), false)
  const poll = [...timers.values()].find((timer) => timer.delay === 1000)
  assert.ok(poll)
  revoked = true
  await poll.callback()
  assert.equal(nodes.get('viewer').hidden, true)
  assert.equal(nodes.get('output').textContent, '')
  assert.equal(nodes.get('login').hidden, false)
})

test('staff account is rejected by the page before requesting log data', async () => {
  const nodes = new Map()
  document.getElementById = (id) => {
    if (!nodes.has(id))
      nodes.set(id, { hidden: true, textContent: '', addEventListener() {} })
    return nodes.get(id)
  }
  const calls = []
  replace('fetch', async (url) => {
    calls.push(url)
    return json(200, { role: 'staff' })
  })
  setupLogPage()
  await flush()
  assert.deepEqual(calls, ['/api/auth/me'])
  assert.equal(nodes.get('viewer').hidden, true)
  assert.ok(nodes.get('error').textContent.includes('pouze vedení'))
})
