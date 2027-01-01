function csrfToken() { // ctu pouze CSRF cookie; pristupove HttpOnly tokeny nejsou pro JavaScript dostupne.
  for (const name of ['__Host-shift_csrf', 'shift_csrf']) {
    const cookie = document.cookie
      .split('; ')
      .find((entry) => entry.startsWith(`${name}=`))
    if (cookie) return decodeURIComponent(cookie.slice(name.length + 1))
  }
  return null
}
// serverovou chybu prevadim na Error se stavovym kodem pro zobrazeni v aplikaci.
function failure(response) {
  const body = response.data
  const error = new Error(
    typeof body?.detail === 'string'
      ? body.detail
      : `Požadavek selhal (HTTP ${response.status}).`,
  )
  error.status = response.status
  return error
}
// spolecny klient resi JSON, cookie, CSRF, casovy limit a obnoveni prihlaseni.
export function createHttpClient(baseUrl) {
  let refreshPromise = null
  // zmenove pozadavky dostanou CSRF hlavicku; AbortController omezi cekani na server.
  async function send(path, { method = 'GET', body } = {}) {
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 15000)
    try {
      const headers = { Accept: 'application/json' }
      if (body !== undefined) headers['Content-Type'] = 'application/json'
      const csrf = method === 'GET' ? null : csrfToken()
      if (csrf) headers['X-CSRF-Token'] = csrf
      const response = await fetch(`${baseUrl}${path}`, {
        method,
        credentials: 'include',
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
      })
      const data =
        response.status === 204
          ? undefined
          : response.ok
            ? await response.json()
            : await response.json().catch(() => null)
      return { status: response.status, ok: response.ok, data }
    } catch (error) {
      if (error.name === 'AbortError')
        throw new Error('Server neodpověděl včas. Zkus akci znovu.', {
          cause: error,
        })
      if (error instanceof TypeError)
        throw new Error(
          'Backend není dostupný. Zkontroluj jeho adresu a připojení.',
          {
            cause: error,
          },
        )
      throw error
    } finally {
      clearTimeout(timeout)
    }
  }
  // soubihajici pozadavky sdileji obnovu, aby nepouzily stejny jednorazovy token dvakrat.
  async function renew(sentCsrf) {
    if (refreshPromise) return refreshPromise
    // zmenena csrf cookie znamena, ze dvojici tokenu uz obnovil jiny pozadavek nebo karta.
    if (csrfToken() !== sentCsrf) return
    const rotate = async () => {
      if (csrfToken() !== sentCsrf) return
      const response = await send('/auth/refresh', { method: 'POST' })
      if (!response.ok) throw failure(response)
    }
    // webove zamky ridi obnoveni mezi kartami sdilejicimi stejne cookie.
    refreshPromise = navigator.locks
      ? navigator.locks.request('shift-auth-refresh', rotate)
      : rotate()
    try {
      await refreshPromise
    } finally {
      refreshPromise = null
    }
  }
  // po vyprseni prihlaseni obnovim relaci a puvodni pozadavek zopakuji nejvyse jednou.
  return async function request(path, options) {
    const sentCsrf = csrfToken()
    let response = await send(path, options)
    if (
      response.status === 401 &&
      sentCsrf &&
      ![
        '/auth/login',
        '/auth/logout',
        '/auth/refresh',
        '/auth/accounts/password',
      ].includes(path)
    ) {
      await renew(sentCsrf)
      response = await send(path, options)
    }
    if (!response.ok) throw failure(response)
    return response.data
  }
}
