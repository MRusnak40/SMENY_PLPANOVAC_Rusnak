function csrfToken() {
  const cookies = document.cookie.split('; ')
  for (const name of ['__Host-shift_csrf', 'shift_csrf']) {
    const cookie = cookies.find((item) => item.startsWith(`${name}=`))
    if (cookie) return decodeURIComponent(cookie.slice(name.length + 1))
  }
  return null
}

// tato samostatna stranka funguje i bez sluzeb pracovniho prostoru reactu.
export function createLogClient(base = '') {
  let renewing = null
  async function send(path, options = {}) {
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 10000)
    try {
      const headers = { Accept: 'application/json' }
      if (options.body !== undefined)
        headers['Content-Type'] = 'application/json'
      if (options.method === 'POST' && csrfToken())
        headers['X-CSRF-Token'] = csrfToken()
      const response = await fetch(`${base}/api${path}`, {
        ...options,
        headers,
        credentials: 'include',
        signal: controller.signal,
        body:
          options.body === undefined
            ? undefined
            : JSON.stringify(options.body),
      })
      if (!response.ok) {
        const data = await response.json().catch(() => null)
        const error = new Error(
          typeof data?.detail === 'string'
            ? data.detail
            : `Požadavek selhal (${response.status}).`,
        )
        error.status = response.status
        throw error
      }
      return response.status === 204 ? undefined : await response.json()
    } finally {
      clearTimeout(timeout)
    }
  }
  async function renew(previousCsrf) {
    if (renewing) return renewing
    const rotate = () =>
      csrfToken() === previousCsrf
        ? send('/auth/refresh', { method: 'POST' })
        : undefined
    renewing = navigator.locks
      ? navigator.locks.request('shift-auth-refresh', rotate)
      : Promise.resolve().then(rotate)
    try {
      await renewing
    } finally {
      renewing = null
    }
  }
  return async function request(path, options, retry = true) {
    const csrf = csrfToken()
    try {
      return await send(path, options)
    } catch (error) {
      if (
        error.status === 401 &&
        retry &&
        csrf &&
        !['/auth/login', '/auth/logout', '/auth/refresh'].includes(path)
      ) {
        await renew(csrf)
        return request(path, options, false)
      }
      throw error
    }
  }
}

export function setupLogPage(base = '') {
  const byId = (id) => document.getElementById(id)
  const request = createLogClient(base)
  let timer = null
  let generation = 0
  let signedIn = false
  let paused = false
  const status = (text) => {
    byId('status').textContent = text
  }
  const showError = (error) => {
    byId('error').textContent =
      error instanceof TypeError || error.name === 'AbortError'
        ? 'Server není dostupný. Připojení se obnoví při dalším pokusu.'
        : error.message
    byId('error').hidden = false
  }
  function showLogin() {
    signedIn = false
    generation++
    clearTimeout(timer)
    byId('viewer').hidden = true
    byId('output').textContent = ''
    byId('login').hidden = false
    status('Pro zobrazení logů se přihlas účtem vedení.')
  }
  async function poll() {
    if (!signedIn || paused) return
    const active = generation
    try {
      const data = await request('/logs')
      if (active !== generation || !signedIn || paused) return
      const text = data.entries
        .map((entry) => `[${entry.file}] ${entry.text}`)
        .join('\n')
      const output = byId('output')
      // zpravy logu se zobrazuji jako neduveryhodny text, nikoli html.
      output.textContent = text || 'Zatím nejsou žádné záznamy.'
      if (byId('scroll').checked) output.scrollTop = output.scrollHeight
      byId('error').hidden = true
      status(
        `Živě · ${data.files} souborů · ${new Date().toLocaleTimeString('cs-CZ')}${data.truncated ? ' · zobrazen konec logů' : ''}`,
      )
      if (data.unavailable)
        showError(new Error('Některé soubory logů nejsou dostupné.'))
    } catch (error) {
      if (active !== generation) return
      if (error.status === 401 || error.status === 403) showLogin()
      else status('Připojení přerušeno. Zkouším znovu…')
      showError(error)
    } finally {
      if (signedIn && !paused && active === generation)
        timer = setTimeout(poll, 1000)
    }
  }
  function openViewer(account) {
    if (account.role !== 'admin') {
      showLogin()
      showError(new Error('Logy může zobrazit pouze vedení.'))
      return
    }
    generation++
    signedIn = true
    paused = false
    clearTimeout(timer)
    byId('pause').textContent = 'Pozastavit'
    byId('login').hidden = true
    byId('viewer').hidden = false
    status('Načítám logy…')
    poll()
  }
  byId('login-form').addEventListener('submit', async (event) => {
    event.preventDefault()
    byId('submit').disabled = true
    byId('error').hidden = true
    try {
      const account = await request('/auth/login', {
        method: 'POST',
        body: {
          email: byId('email').value,
          password: byId('password').value,
        },
      })
      openViewer(account)
    } catch (error) {
      showError(error)
    } finally {
      byId('password').value = ''
      byId('submit').disabled = false
    }
  })
  byId('pause').addEventListener('click', () => {
    paused = !paused
    generation++
    clearTimeout(timer)
    byId('pause').textContent = paused ? 'Pokračovat' : 'Pozastavit'
    if (paused) status('Výpis pozastaven.')
    else poll()
  })
  byId('logout').addEventListener('click', async () => {
    byId('logout').disabled = true
    try {
      await request('/auth/logout', { method: 'POST' })
      byId('error').hidden = true
      showLogin()
    } catch (error) {
      showError(error)
    } finally {
      byId('logout').disabled = false
    }
  })
  byId('clear').addEventListener('click', async () => {
    if (!signedIn || !window.confirm('Vyčistit všechny logy?')) return
    const active = ++generation
    clearTimeout(timer)
    byId('clear').disabled = true
    byId('error').hidden = true
    try {
      const data = await request('/logs/clear', { method: 'POST' })
      if (active !== generation || !signedIn) return
      byId('output').textContent = data.unavailable
        ? 'Některé záznamy se nepodařilo vyčistit.'
        : 'Logy byly vyčištěny.'
      status(`Vyčištěno ${data.cleared} souborů logů.`)
      if (data.unavailable)
        showError(new Error(`${data.unavailable} souborů se nepodařilo vyčistit.`))
    } catch (error) {
      if (active !== generation) return
      if (error.status === 401 || error.status === 403) showLogin()
      showError(error)
    } finally {
      byId('clear').disabled = false
      if (signedIn && !paused && active === generation)
        timer = setTimeout(poll, 1000)
    }
  })
  request('/auth/me')
    .then(openViewer)
    .catch((error) => {
      showLogin()
      if (error.status !== 401) showError(error)
    })
}

if (typeof document !== 'undefined' && document.getElementById('login-form'))
  setupLogPage(window.location.pathname.replace(/\/logs\/?$/, ''))
