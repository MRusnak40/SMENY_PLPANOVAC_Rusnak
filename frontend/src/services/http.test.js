import assert from 'node:assert/strict'
import { afterEach, beforeEach, test } from 'node:test'
import { createHttpClient } from './http.js'

const originals = new Map(
  ['document', 'navigator', 'fetch'].map((name) => [
    name,
    Object.getOwnPropertyDescriptor(globalThis, name),
  ]),
)

function replace(name, value) {
  Object.defineProperty(globalThis, name, {
    value,
    writable: true,
    configurable: true,
  })
}

function json(status, data = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

beforeEach(() => {
  replace('document', { cookie: 'shift_csrf=old-csrf' })
  replace('navigator', {})
})

afterEach(() => {
  for (const [name, descriptor] of originals) {
    if (descriptor) Object.defineProperty(globalThis, name, descriptor)
    else delete globalThis[name]
  }
})

test('expired access is refreshed once and the mutation uses the new CSRF', async () => {
  const calls = []
  replace('fetch', async (url, options) => {
    calls.push({ url, options })
    if (url.endsWith('/auth/refresh')) {
      assert.equal(options.headers['X-CSRF-Token'], 'old-csrf')
      document.cookie = 'shift_csrf=new-csrf'
      return json(200, { id: '1' })
    }
    return calls.length === 1 ? json(401) : json(200, { saved: true })
  })
  const request = createHttpClient('/api')
  assert.deepEqual(
    await request('/requests/1', {
      method: 'PATCH',
      body: { status: 'draft' },
    }),
    { saved: true },
  )
  assert.deepEqual(
    calls.map(({ url }) => url),
    ['/api/requests/1', '/api/auth/refresh', '/api/requests/1'],
  )
  assert.equal(calls[2].options.headers['X-CSRF-Token'], 'new-csrf')
  assert.equal(calls[2].options.body, calls[0].options.body)
  assert.ok(calls.every(({ options }) => options.credentials === 'include'))
})

test('concurrent 401 responses share a single pending refresh', async () => {
  let releaseRefresh
  const held = new Promise((resolve) => {
    releaseRefresh = resolve
  })
  let refreshing = 0
  replace('fetch', async (url) => {
    if (url.endsWith('/auth/refresh')) {
      refreshing++
      await held
      document.cookie = 'shift_csrf=new-csrf'
      return json(200)
    }
    return document.cookie.includes('new-csrf') ? json(200) : json(401)
  })
  const request = createHttpClient('/api')
  const requests = [request('/workspace'), request('/auth/me')]
  // Allow both initial responses to enter the shared refresh.
  await new Promise((resolve) => setTimeout(resolve, 0))
  assert.equal(refreshing, 1)
  releaseRefresh()
  await Promise.all(requests)
  assert.equal(refreshing, 1)
})

test('a late 401 uses the pair already refreshed by another request', async () => {
  let attempts = 0
  replace('fetch', async () => {
    attempts++
    if (attempts === 1) {
      document.cookie = 'shift_csrf=from-another-tab'
      return json(401)
    }
    return json(200, { id: '1' })
  })
  assert.deepEqual(await createHttpClient('/api')('/auth/me'), { id: '1' })
  assert.equal(attempts, 2)
})

test('cross-tab lock checks whether another tab already refreshed', async () => {
  let locks = 0
  replace('navigator', {
    locks: {
      request: async (name, callback) => {
        assert.equal(name, 'shift-auth-refresh')
        locks++
        document.cookie = 'shift_csrf=from-another-tab'
        return callback()
      },
    },
  })
  let attempts = 0
  replace('fetch', async (url) => {
    assert.ok(!url.endsWith('/auth/refresh'))
    return ++attempts === 1 ? json(401) : json(200)
  })
  await createHttpClient('/api')('/workspace')
  assert.equal(locks, 1)
  assert.equal(attempts, 2)
})

test('failed refresh is propagated without retrying the mutation', async () => {
  const calls = []
  replace('fetch', async (url) => {
    calls.push(url)
    return json(401, { detail: 'Expired login' })
  })
  await assert.rejects(
    createHttpClient('/api')('/requests', { method: 'POST' }),
    {
      status: 401,
      message: 'Expired login',
    },
  )
  assert.deepEqual(calls, ['/api/requests', '/api/auth/refresh'])
})

test('a second 401 stops without an endless refresh loop', async () => {
  const calls = []
  replace('fetch', async (url) => {
    calls.push(url)
    return json(url.endsWith('/auth/refresh') ? 200 : 401)
  })
  await assert.rejects(createHttpClient('/api')('/workspace'), {
    status: 401,
  })
  assert.deepEqual(calls, [
    '/api/workspace',
    '/api/auth/refresh',
    '/api/workspace',
  ])
})

test('authentication endpoints and anonymous requests do not auto-refresh', async () => {
  let calls = 0
  replace('fetch', async () => {
    calls++
    return json(401)
  })
  const request = createHttpClient('/api')
  for (const path of [
    '/auth/login',
    '/auth/logout',
    '/auth/refresh',
    '/auth/accounts/password',
  ]) {
    await assert.rejects(request(path, { method: 'POST' }), { status: 401 })
  }
  document.cookie = ''
  await assert.rejects(request('/auth/me'), { status: 401 })
  assert.equal(calls, 5)
})

test('non-authentication errors never trigger refresh', async () => {
  let calls = 0
  replace('fetch', async () => {
    calls++
    return json(403)
  })
  await assert.rejects(
    createHttpClient('/api')('/requests', { method: 'POST' }),
    {
      status: 403,
    },
  )
  assert.equal(calls, 1)
})
