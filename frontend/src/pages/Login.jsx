import { useState } from 'react'
import { demoAccounts } from '../services/demo'
import { isDemo } from '../services/api'
import {
  Avatar,
  Badge,
  Button,
  Field,
  Icon,
  Input,
  Notice,
} from '../components/ui'

export default function Login({ onLogin, busy, error }) {
  const [email, setEmail] = useState(isDemo ? 'jan@smeny.demo' : '')
  const [password, setPassword] = useState(isDemo ? 'demo123' : '')
  const [showPassword, setShowPassword] = useState(false)
  const [account, setAccount] = useState('jan')
  function choose(person) {
    setAccount(person.id)
    setEmail(person.email)
    setPassword('demo123')
  }
  return (
    <main className="flex min-h-dvh items-center justify-center bg-canvas p-4 font-sans text-ink selection:bg-brand-soft selection:text-brand sm:p-8">
      <div
        className={`grid w-full max-w-[920px] items-center gap-10 ${isDemo ? 'md:grid-cols-[1fr_320px]' : 'md:max-w-md'}`}
      >
        <section className="rounded-2xl border border-line bg-white px-6 py-9 sm:px-12 sm:py-12">
          <div className="mb-8 flex flex-col items-center">
            <span className="mb-5 flex size-12 items-center justify-center rounded-xl bg-brand text-white">
              <Icon name="calendar" className="size-6" />
            </span>
            <h1 className="text-3xl font-semibold tracking-tight">Směny</h1>
            <p className="mt-2 text-sm text-muted">Plánování personálu</p>
          </div>
          <h2 className="mb-7 text-center text-xl font-semibold">Přihlášení</h2>
          <form
            onSubmit={(event) => {
              event.preventDefault()
              onLogin({ email, password })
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
                onChange={(e) => setEmail(e.target.value)}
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
                  onChange={(e) => setPassword(e.target.value)}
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
            {error && (
              <div role="alert">
                <Notice tone="red">{error}</Notice>
              </div>
            )}
            <Button type="submit" className="w-full" disabled={busy}>
              {busy ? 'Přihlašování…' : 'Přihlásit se'}
              {!busy && <Icon name="arrow" className="size-4" />}
            </Button>
          </form>
          <p className="mt-7 text-center text-xs text-muted">
            Přístup vytváří vedení.
          </p>
        </section>
        {isDemo && (
          <aside>
            <Badge tone="blue">Interaktivní ukázka</Badge>
            <h2 className="mt-4 text-xl font-semibold tracking-tight">
              Vyzkoušej obě role
            </h2>
            <p className="mt-2 mb-6 text-sm leading-relaxed text-muted">
              Vyber účet a přihlas se. Data jsou ukázková a po obnovení stránky
              se vrátí do původního stavu.
            </p>
            <div className="space-y-3">
              {demoAccounts.slice(0, 4).map((person) => (
                <button
                  key={person.id}
                  type="button"
                  onClick={() => choose(person)}
                  aria-pressed={account === person.id}
                  className={`flex min-h-18 w-full items-center gap-3 rounded-xl border p-3 text-left outline-none focus-visible:ring-2 focus-visible:ring-brand motion-safe:transition-colors ${account === person.id ? 'border-brand/50 bg-brand-soft' : 'border-line bg-white hover:border-brand/40'}`}
                >
                  <Avatar name={person.name} />
                  <span className="flex-1">
                    <span className="block text-sm font-semibold">
                      {person.name}
                    </span>
                    <span className="mt-0.5 block text-xs text-muted">
                      {person.role === 'admin'
                        ? 'Vedení · správa a plánování'
                        : `${person.profession} · personál`}
                    </span>
                  </span>
                  {account === person.id && (
                    <Icon name="check" className="size-4 text-brand" />
                  )}
                </button>
              ))}
            </div>
            <p className="mt-5 text-xs text-muted">
              Heslo pro ukázkové účty:{' '}
              <span className="font-semibold text-ink">demo123</span>
            </p>
          </aside>
        )}
      </div>
    </main>
  )
}
