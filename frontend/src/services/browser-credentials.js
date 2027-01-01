// ulozeni hesla obstarava spravce prihlasovacich udaju prohlizece.
export async function readSavedLogin({ // udaje ctu pres bezpecne rozhrani prohlizece; pri zruseni nabidky muze uzivatel psat rucne.
  email,
  mediation = 'silent',
  signal,
} = {}) {
  if (
    !globalThis.isSecureContext ||
    typeof globalThis.PasswordCredential !== 'function' ||
    !globalThis.navigator?.credentials?.get
  )
    return null
  try {
    const saved = await globalThis.navigator.credentials.get({
      password: true,
      mediation,
      signal,
    })
    if (
      signal?.aborted ||
      saved?.type !== 'password' ||
      typeof saved.id !== 'string' ||
      !saved.id ||
      typeof saved.password !== 'string' ||
      !saved.password ||
      (email && saved.id.toLowerCase() !== email.toLowerCase())
    )
      return null
    return { email: saved.id, password: saved.password }
  } catch {
    // zavreni nabidky nebo nedostupny spravce nesmi zablokovat rucni prihlaseni.
    return null
  }
}
// nabidnu ulozeni do spravce prohlizece; heslo neukladam do localStorage aplikace.
export async function rememberLogin({ email, password }, name) {
  if (
    !globalThis.isSecureContext ||
    typeof globalThis.PasswordCredential !== 'function' ||
    !globalThis.navigator?.credentials?.store
  )
    return false
  try {
    await globalThis.navigator.credentials.store(
      new globalThis.PasswordCredential({ id: email, password, name }),
    )
    return true
  } catch {
    return false
  }
}
