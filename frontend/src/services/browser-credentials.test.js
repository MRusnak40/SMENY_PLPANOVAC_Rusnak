import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readSavedLogin, rememberLogin } from './browser-credentials.js'

const saved = {
  type: 'password',
  id: 'manager@example.com',
  password: 'example-test-password',
}

function browser(
  t,
  { get = async () => saved, store = async () => {} } = {},
) {
  const values = {
    isSecureContext: true,
    navigator: { credentials: { get, store } },
    PasswordCredential: class {
      constructor(data) {
        Object.assign(this, data, { type: 'password' })
      }
    },
  }
  for (const [key, value] of Object.entries(values)) {
    const original = Object.getOwnPropertyDescriptor(globalThis, key)
    Object.defineProperty(globalThis, key, { configurable: true, value })
    t.after(() => {
      if (original) Object.defineProperty(globalThis, key, original)
      else delete globalThis[key]
    })
  }
}

test('startup requests silent autofill without submitting login', async (t) => {
  let options
  browser(t, {
    get: async (value) => {
      options = value
      return saved
    },
  })
  assert.deepEqual(await readSavedLogin(), {
    email: saved.id,
    password: saved.password,
  })
  assert.equal(options.password, true)
  assert.equal(options.mediation, 'silent')
})

test('account selection accepts only the selected account password', async (t) => {
  browser(t)
  assert.equal(await readSavedLogin({ email: 'staff@example.com' }), null)
  assert.equal(
    (await readSavedLogin({ email: 'MANAGER@example.com' })).email,
    saved.id,
  )
})

test('canceled lookup cannot overwrite a later account or manual input', async (t) => {
  const controller = new AbortController()
  browser(t, {
    get: async () => {
      controller.abort()
      return saved
    },
  })
  assert.equal(await readSavedLogin({ signal: controller.signal }), null)
})

test('missing credentials and declined browser prompts leave manual login available', async (t) => {
  browser(t, { get: async () => null })
  assert.equal(await readSavedLogin(), null)
  globalThis.navigator.credentials.get = async () => {
    throw new Error('Declined')
  }
  globalThis.navigator.credentials.store = async () => {
    throw new Error('Declined')
  }
  assert.equal(await readSavedLogin(), null)
  assert.equal(
    await rememberLogin(
      { email: saved.id, password: saved.password },
      'Manager',
    ),
    false,
  )
})

test('successful login credentials are passed only to the browser store', async (t) => {
  let stored
  browser(t, {
    store: async (value) => {
      stored = value
    },
  })
  assert.equal(
    await rememberLogin(
      { email: saved.id, password: saved.password },
      'Manager',
    ),
    true,
  )
  assert.equal(stored.id, saved.id)
  assert.equal(stored.name, 'Manager')
  assert.equal(stored.password, saved.password)
  assert.equal(stored.type, 'password')
})

test('unsupported browsers keep ordinary password autofill and manual login usable', async (t) => {
  browser(t)
  delete globalThis.PasswordCredential
  assert.equal(await readSavedLogin(), null)
  assert.equal(
    await rememberLogin(
      { email: saved.id, password: saved.password },
      'Manager',
    ),
    false,
  )
})
