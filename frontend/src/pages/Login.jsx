import { useEffect, useRef, useState } from 'react'
import { demoAccounts } from '../services/demo'
import { api, isDemo } from '../services/api'
import { readSavedLogin } from '../services/browser-credentials'
import {
  Avatar,
  Badge,
  Button,
  Field,
  Icon,
  Input,
  Notice,
} from '../components/ui'
// formular predava prihlaseni do App; heslo a opravneni u skutecneho API overuje backend.
export default function Login({ onLogin, busy, error }) {
  const [email, setEmail] = useState(isDemo ? 'jan@smeny.demo' : '')
  const [password, setPassword] = useState(isDemo ? 'demo123' : '')
  const [showPassword, setShowPassword] = useState(false)
  const [accountPasswords, setAccountPasswords] = useState({})
  const [visibleAccountPassword, setVisibleAccountPassword] = useState(null)
  const credentialRequest = useRef(null)
  const [credentialNotice, setCredentialNotice] = useState('')
  const [accounts, setAccounts] = useState(isDemo ? demoAccounts : [])
  const [pickerEnabled, setPickerEnabled] = useState(isDemo)
  const [pickerError, setPickerError] = useState('')
  const [savingAccount, setSavingAccount] = useState(null)
  useEffect(() => { // vyvojovy vyber uctu zobrazim jen tehdy, kdyz ho server vylozene povoli.
    if (isDemo) return
    let active = true
    api.getLoginAccounts().then(
      (result) => {
        if (!active) return
        setAccounts(result.accounts)
        setPickerEnabled(result.enabled)
      },
      () => {
        if (active) setPickerError('Seznam účtů se nepodařilo načíst.')
      },
    )
    return () => {
      active = false
    }
  }, [])
  useEffect(() => { // ulozene prihlaseni nabidne spravce udaju prohlizece; rucni zadani zustava dostupne.
    if (isDemo) return
    const controller = new AbortController()
    credentialRequest.current = controller
    readSavedLogin({ signal: controller.signal }).then((saved) => {
      if (controller.signal.aborted || !saved) return
      setEmail(saved.email)
      setPassword(saved.password)
      setAccountPasswords((current) => ({
        ...current,
        [saved.email.toLowerCase()]: saved.password,
      }))
    })
    return () => {
      controller.abort()
      credentialRequest.current?.abort()
    }
  }, [])
  function cancelCredentialRequest() {
    credentialRequest.current?.abort()
  }
  async function choose(person) { // vybrany ucet predvyplnim; samotne prihlaseni stale musi potvrdit API.
    cancelCredentialRequest()
    const enteredPassword =
      accountPasswords[person.email.toLowerCase()] ?? person.password ?? ''
    setEmail(person.email)
    setPassword(isDemo ? 'demo123' : enteredPassword)
    setShowPassword(false)
    setVisibleAccountPassword(null)
    setCredentialNotice('')
    if (isDemo) return
    if (enteredPassword) {
      if (enteredPassword !== person.password) {
        setSavingAccount(person.id)
        setPickerError('')
        try {
          await api.saveLoginAccountPassword({
            email: person.email,
            password: enteredPassword,
          })
          setAccounts((current) =>
            current.map((item) =>
              item.id === person.id
                ? { ...item, password: enteredPassword }
                : item,
            ),
          )
        } catch (failure) {
          setPickerError(`Heslo se neuložilo: ${failure.message}`)
        } finally {
          setSavingAccount(null)
        }
      }
      return
    }
    const controller = new AbortController()
    credentialRequest.current = controller
    const saved = await readSavedLogin({
      email: person.email,
      mediation: 'optional',
      signal: controller.signal,
    })
    if (controller.signal.aborted) return
    if (saved) {
      setPassword(saved.password)
      setAccountPasswords((current) => ({
        ...current,
        [person.email.toLowerCase()]: saved.password,
      }))
    } else
      setCredentialNotice(
        'Heslo není dostupné ze správce hesel. Zadej ho ručně.',
      )
  }
  function updateAccountPassword(person, value) {
    cancelCredentialRequest()
    setAccountPasswords((current) => ({
      ...current,
      [person.email.toLowerCase()]: value,
    }))
    if (email.toLowerCase() === person.email.toLowerCase()) {
      setPassword(value)
      setCredentialNotice('')
    }
  }
  return (
    <main className="flex min-h-dvh items-center justify-center bg-canvas p-4 font-sans text-ink selection:bg-brand-soft selection:text-brand sm:p-8">
      <div
        className={`grid w-full max-w-[920px] items-center gap-10 ${pickerEnabled || pickerError ? 'md:grid-cols-[1fr_320px]' : 'md:max-w-md'}`}
      >
        <section className="rounded-2xl border border-line bg-white px-6 py-9 sm:px-12 sm:py-12">
          <div className="mb-8 flex flex-col items-center">
            <span className="mb-5 flex size-12 items-center justify-center rounded-xl bg-brand text-white">
              <Icon name="calendar" className="size-6" />
            </span>
            <h1 className="text-3xl font-semibold tracking-tight">Směny</h1>
            <p className="mt-2 text-sm text-muted">Plánování personálu</p>
          </div>
          <h2 className="mb-7 text-center text-xl font-semibold">
            Přihlášení
          </h2>
          <form
            method="post"
            autoComplete="on"
            onSubmit={(event) => {
              event.preventDefault()
              if (savingAccount !== null) return
              cancelCredentialRequest()
              // automaticke vyplneni prohlizece muze zmenit vstup bez udalosti zmeny reactu.
              const fields = new FormData(event.currentTarget)
              onLogin({
                email: fields.get('email'),
                password: fields.get('password'),
              })
            }}
            className="space-y-5"
          >
            <Field label="E-mail">
              <Input
                name="email"
                autoComplete="username"
                type="email"
                required
                placeholder="Zadej e-mail"
                value={email}
                onChange={(e) => {
                  cancelCredentialRequest()
                  setEmail(e.target.value)
                  setPassword('')
                  setCredentialNotice('')
                }}
              />
            </Field>
            <Field label="Heslo">
              <span className="relative">
                <Input
                  name="password"
                  className="pr-12"
                  autoComplete="current-password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  placeholder="Zadej heslo"
                  value={password}
                  onChange={(e) => {
                    cancelCredentialRequest()
                    setPassword(e.target.value)
                    if (pickerEnabled)
                      setAccountPasswords((current) => ({
                        ...current,
                        [email.toLowerCase()]: e.target.value,
                      }))
                    setCredentialNotice('')
                  }}
                />
                <button
                  type="button"
                  aria-label={showPassword ? 'Skrýt heslo' : 'Zobrazit heslo'}
                  aria-pressed={showPassword}
                  onClick={() => setShowPassword((value) => !value)}
                  className="absolute inset-y-1 right-1 flex w-9 items-center justify-center rounded-md text-muted outline-none hover:text-brand focus-visible:ring-2 focus-visible:ring-brand"
                >
                  <Icon name="eye" className="size-4" />
                </button>
              </span>
            </Field>
            {!isDemo && (
              <p role="status" className="text-xs leading-relaxed text-muted">
                {credentialNotice ||
                  'Po úspěšném přihlášení potvrď uložení hesla v prohlížeči. Příště se může doplnit automaticky.'}
              </p>
            )}
            {error && (
              <div role="alert">
                <Notice tone="red">{error}</Notice>
              </div>
            )}
            <Button
              type="submit"
              className="w-full"
              disabled={busy || savingAccount !== null}
            >
              {busy ? 'Přihlašování…' : 'Přihlásit se'}
              {!busy && <Icon name="arrow" className="size-4" />}
            </Button>
          </form>
          <p className="mt-7 text-center text-xs text-muted">
            Přístup vytváří vedení.
          </p>
        </section>
        {(pickerEnabled || pickerError) && (
          <aside>
            <Badge tone="blue">
              {isDemo ? 'Interaktivní ukázka' : 'Testovací režim'}
            </Badge>
            <h2 className="mt-4 text-xl font-semibold tracking-tight">
              {isDemo ? 'Vyzkoušej obě role' : 'Účty v databázi'}
            </h2>
            <p className="mt-2 mb-6 text-sm leading-relaxed text-muted">
              {isDemo
                ? 'Vyber účet a přihlas se. Data jsou ukázková a po obnovení stránky se vrátí do původního stavu.'
                : 'Kliknutím na účet doplníš e-mail i heslo. Nové testovací heslo zadej pod účtem a kliknutím ulož.'}
            </p>
            {pickerError && <Notice tone="red">{pickerError}</Notice>}
            {pickerEnabled && !accounts.length && (
              <p className="text-sm text-muted">
                Zatím nejsou vytvořené žádné účty.
              </p>
            )}
            <div className="max-h-[60dvh] space-y-3 overflow-y-auto p-1">
              {accounts.map((person) => (
                <div
                  key={person.id}
                  className={`overflow-hidden rounded-xl border ${email.toLowerCase() === person.email.toLowerCase() ? 'border-brand/50 bg-brand-soft' : 'border-line bg-white'}`}
                >
                  <button
                    type="button"
                    disabled={
                      busy ||
                      savingAccount !== null ||
                      person.active === false
                    }
                    onClick={() => choose(person)}
                    aria-pressed={
                      email.toLowerCase() === person.email.toLowerCase()
                    }
                    className="flex min-h-18 w-full items-center gap-3 rounded-xl p-3 text-left outline-none hover:bg-brand-soft/60 focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-brand disabled:cursor-not-allowed disabled:opacity-50 motion-safe:transition-colors"
                  >
                    <Avatar name={person.name} />
                    <span className="flex-1">
                      <span className="block text-sm font-semibold">
                        {person.name}
                      </span>
                      <span className="mt-0.5 block text-xs text-muted">
                        {person.role === 'admin'
                          ? 'Vedení · správa a plánování'
                          : person.profession
                            ? `${person.profession} · personál`
                            : 'Personál'}
                        {person.active === false && ' · neaktivní'}
                      </span>
                      {!isDemo && (
                        <span className="mt-1 block break-all text-xs text-muted">
                          {person.email}
                        </span>
                      )}
                      {!isDemo && (
                        <span className="mt-1 block break-all text-xs text-ink">
                          Heslo: {person.password ?? 'Zatím neuložené'}
                        </span>
                      )}
                    </span>
                    {email.toLowerCase() === person.email.toLowerCase() && (
                      <Icon name="check" className="size-4 text-brand" />
                    )}
                  </button>
                  {!isDemo && (
                    <div className="border-t border-line px-3 pt-3 pb-4">
                      <Field label="Heslo">
                        <span className="relative">
                          <Input
                            name={`account-password-${person.id}`}
                            aria-label={`Heslo pro ${person.email}`}
                            type={
                              visibleAccountPassword === person.id
                                ? 'text'
                                : 'password'
                            }
                            autoComplete="off"
                            className="pr-12"
                            placeholder="Zadej heslo k účtu"
                            disabled={
                              busy ||
                              savingAccount !== null ||
                              person.active === false
                            }
                            value={
                              accountPasswords[person.email.toLowerCase()] ??
                              person.password ??
                              ''
                            }
                            onChange={(event) =>
                              updateAccountPassword(
                                person,
                                event.target.value,
                              )
                            }
                            onKeyDown={(event) => {
                              if (event.key === 'Enter') {
                                event.preventDefault()
                                choose(person)
                              }
                            }}
                          />
                          <button
                            type="button"
                            aria-label={`${visibleAccountPassword === person.id ? 'Skrýt' : 'Zobrazit'} heslo pro ${person.email}`}
                            aria-pressed={
                              visibleAccountPassword === person.id
                            }
                            disabled={
                              busy ||
                              savingAccount !== null ||
                              person.active === false
                            }
                            onClick={() =>
                              setVisibleAccountPassword((current) =>
                                current === person.id ? null : person.id,
                              )
                            }
                            className="absolute inset-y-1 right-1 flex w-9 items-center justify-center rounded-md text-muted outline-none hover:text-brand focus-visible:ring-2 focus-visible:ring-brand disabled:opacity-50"
                          >
                            <Icon name="eye" className="size-4" />
                          </button>
                        </span>
                      </Field>
                    </div>
                  )}
                </div>
              ))}
            </div>
            <p className="mt-5 text-xs text-muted">
              {isDemo ? (
                <>
                  Heslo pro ukázkové účty:{' '}
                  <span className="font-semibold text-ink">demo123</span>
                </>
              ) : savingAccount !== null ? (
                'Ukládání testovacího hesla…'
              ) : (
                'Testovací kopie hesel jsou uložené na serveru. Samotné přihlášení potvrdíš tlačítkem.'
              )}
            </p>
          </aside>
        )}
      </div>
    </main>
  )
}
