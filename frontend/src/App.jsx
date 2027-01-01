import { useCallback, useEffect, useRef, useState } from 'react'
import { api, isDemo } from './services/api'
import { rememberLogin } from './services/browser-credentials'
import { demoAccounts } from './services/demo'
import { Avatar, Badge, Button, Dialog, Icon, Notice } from './components/ui'
import { WorkspaceConnection } from './components/WorkspaceConnection'
import Login from './pages/Login'
import { SchedulesPage, DayPage } from './pages/Schedules'
import { EmployeesPage, EmployeeForm } from './pages/Employees'
import { RequestsPage, RequestForm } from './pages/Requests'
import { GenerationPage } from './pages/Generation'
import { SwapsPage, SwapCreatePage, SwapDetailPage } from './pages/Swaps'
import { SettingsPage } from './pages/Settings'
import { ExportPage } from './pages/Export'
import { ProfilePage } from './pages/Profile'

const adminItems = [
  ['overview', 'Přehled', 'grid'],
  ['schedules', 'Rozpisy', 'calendar'],
  ['employees', 'Zaměstnanci', 'users'],
  ['requests', 'Požadavky', 'clipboard'],
  ['generation', 'Generování', 'cpu'],
  ['swaps', 'Výměny', 'swap'],
  ['export', 'Export PDF', 'download'],
  ['settings', 'Nastavení', 'settings'],
]
const staffItems = [
  ['overview', 'Přehled', 'grid'],
  ['schedules', 'Rozpis směn', 'calendar'],
  ['requests', 'Moje požadavky', 'clipboard'],
  ['swaps', 'Výměny', 'swap'],
  ['export', 'Export PDF', 'download'],
  ['profile', 'Můj profil', 'users'],
]
const parents = {
  employee: 'employees',
  request: 'requests',
  'swap-detail': 'swaps',
  'swap-create': 'swaps',
  day: 'schedules',
}
function Sidebar({ user, route, navigate, onLogout, busy, compact = false }) { // menu prizpusobuji roli; skutecnou ochranu operaci stale zajistuje backend.
  const items = user.role === 'admin' ? adminItems : staffItems
  const active = parents[route.name] || route.name
  return (
    <div className={`flex flex-col ${compact ? '' : 'h-dvh'}`}>
      <div
        className={`flex items-center gap-3 ${compact ? 'mb-6' : 'px-7 pt-8 pb-12'}`}
      >
        <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-brand text-white">
          <Icon name="calendar" className="size-6" />
        </span>
        <div>
          <p className="text-xl font-semibold tracking-tight">Směny</p>
          <p className="mt-0.5 text-[11px] text-muted">Plánování personálu</p>
        </div>
      </div>
      <nav
        aria-label="Hlavní navigace"
        className={`space-y-2 ${compact ? '' : 'px-4'}`}
      >
        {items.map(([id, label, icon]) => (
          <button
            key={id}
            type="button"
            aria-current={active === id ? 'page' : undefined}
            onClick={() =>
              navigate(id, id === 'profile' ? { id: user.id } : {})
            }
            className={`group flex min-h-12 w-full items-center gap-3.5 rounded-lg px-4 py-3 text-left text-sm outline-none focus-visible:ring-2 focus-visible:ring-brand motion-safe:transition-colors ${active === id ? 'bg-brand-soft font-semibold text-brand' : 'text-muted hover:bg-brand-soft/60 hover:text-brand'}`}
          >
            <Icon name={icon} className="size-[19px]" />
            {label}
          </button>
        ))}
      </nav>
      <div
        className={`${compact ? 'mt-8' : 'mx-6 mt-auto mb-6'} flex items-center gap-2 border-t border-line pt-5`}
      >
        <button
          onClick={() => navigate('profile', { id: user.id })}
          className="flex min-w-0 flex-1 items-center gap-3 rounded-lg text-left outline-none hover:text-brand focus-visible:ring-2 focus-visible:ring-brand"
        >
          <Avatar name={user.name} />
          <span className="min-w-0">
            <span className="block truncate text-sm font-semibold">
              {user.name}
            </span>
            <span className="mt-0.5 block text-xs text-muted">
              {user.role === 'admin' ? 'Vedení' : 'Personál'}
            </span>
          </span>
        </button>
        <button
          type="button"
          aria-label="Odhlásit se"
          title="Odhlásit se"
          disabled={busy}
          onClick={onLogout}
          className="flex size-9 shrink-0 items-center justify-center rounded-lg text-muted outline-none hover:bg-brand-soft hover:text-brand focus-visible:ring-2 focus-visible:ring-brand disabled:opacity-40"
        >
          <Icon name="logout" className="size-4" />
        </button>
      </div>
    </div>
  )
}
// zde drzim uzivatele, workspace a zvolenou obrazovku a propojuji stranky se sluzbami.
export default function App() {
  const [user, setUser] = useState(null)
  const [data, setData] = useState(null)
  const [workspaceError, setWorkspaceError] = useState(null)
  const authEpoch = useRef(0)
  const [route, setRoute] = useState({ name: 'overview', params: {} })
  const [busy, setBusy] = useState(!isDemo)
  const [loginError, setLoginError] = useState('')
  const [error, setError] = useState('')
  const [notification, setNotification] = useState('')
  const [mobileMenu, setMobileMenu] = useState(false)
  const [report, setReport] = useState(false)
  const notify = useCallback((message) => setNotification(message), [])
  const navigate = useCallback((name, params = {}) => {
    setRoute({ name, params })
    setMobileMenu(false)
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [])
  const refresh = useCallback(async () => { // workspace znovu nacitam z API; zastaralou odpoved po zmene prihlaseni nepouziji.
    const epoch = authEpoch.current
    try {
      const workspace = await api.loadWorkspace()
      if (epoch !== authEpoch.current) return
      setData(workspace)
      setWorkspaceError(null)
      setError('')
      return workspace
    } catch (failure) {
      if (epoch !== authEpoch.current) throw failure
      setWorkspaceError(failure)
      if (failure.status === 401) {
        setUser(null)
        setData(null)
        setLoginError('Přihlášení vypršelo. Přihlas se znovu.')
      }
      setError(failure.message)
      throw failure
    }
  }, [])
  const perform = useCallback( // spolecna cesta pro zmeny: zavolam API, obnovim workspace a zobrazim vysledek operace.
    async (method, payload, message) => {
      const epoch = authEpoch.current
      setBusy(true)
      setError('')
      try {
        const result = await api[method](payload)
        if (epoch !== authEpoch.current) return null
        const workspace = await refresh()
        if (epoch !== authEpoch.current) return null
        if (message) notify(message)
        return { data: result, workspace }
      } catch (failure) {
        if (epoch !== authEpoch.current) return null
        if (failure.status === 401) {
          setUser(null)
          setData(null)
          setLoginError('Přihlášení vypršelo. Přihlas se znovu.')
        }
        setError(failure.message)
        return null
      } finally {
        if (epoch === authEpoch.current) setBusy(false)
      }
    },
    [notify, refresh],
  )
  async function login(credentials) { // prihlaseni oddeluji od nacitani workspace, aby chyba dat nezrusila uspesnou relaci.
    const epoch = ++authEpoch.current
    setBusy(true)
    setLoginError('')
    setError('')
    setWorkspaceError(null)
    let authenticated = false
    try {
      const account = await api.login(credentials)
      if (epoch !== authEpoch.current) return
      authenticated = true
      if (!isDemo) void rememberLogin(credentials, account.name)
      setUser(account)
      setData(null)
      await refresh()
      if (epoch === authEpoch.current) navigate('overview')
    } catch (failure) {
      if (epoch !== authEpoch.current) return
      if (authenticated || user) setError(failure.message)
      else setLoginError(failure.message)
    } finally {
      if (epoch === authEpoch.current) setBusy(false)
    }
  }
  async function logout() { // nejdrive zrusim relaci na serveru a potom vycistim mistniho uzivatele a jeho data.
    const epoch = ++authEpoch.current
    setBusy(true)
    try {
      await api.logout()
    } catch (failure) {
      if (epoch !== authEpoch.current) return
      if (failure.status !== 401) {
        setError(failure.message)
        return
      }
    } finally {
      if (epoch === authEpoch.current) setBusy(false)
    }
    if (epoch !== authEpoch.current) return
    setUser(null)
    setData(null)
    setWorkspaceError(null)
    setLoginError('')
    setNotification('')
    setMobileMenu(false)
  }
  async function retryWorkspace() { // opakuji pouze nacteni pracovnich dat; uzivatel nemusi znovu zadavat heslo.
    const epoch = authEpoch.current
    setBusy(true)
    setError('')
    setWorkspaceError(null)
    try {
      await refresh()
      if (epoch === authEpoch.current) navigate('overview')
    } catch {
      // obnoveni uz nastavilo odpovidajici chybu dat nebo prihlaseni.
    } finally {
      if (epoch === authEpoch.current) setBusy(false)
    }
  }
  useEffect(() => { // po obnoveni stranky zkusim obnovit prihlaseni ze serverovych cookie a nactu workspace.
    if (isDemo) return
    const epoch = authEpoch.current
    let active = true
    async function restoreSession() {
      try {
        const account = await api.getCurrentUser()
        if (!active || epoch !== authEpoch.current) return
        setUser(account)
        const workspace = await api.loadWorkspace()
        if (active && epoch === authEpoch.current) {
          setData(workspace)
          setWorkspaceError(null)
        }
      } catch (failure) {
        if (!active || epoch !== authEpoch.current) return
        if (failure.status === 401) {
          setUser(null)
          setData(null)
        } else {
          setWorkspaceError(failure)
          setLoginError(failure.message)
        }
      } finally {
        if (active && epoch === authEpoch.current) setBusy(false)
      }
    }
    restoreSession()
    return () => {
      active = false
    }
  }, [])
  useEffect(() => {
    if (!notification) return
    const timer = setTimeout(() => setNotification(''), 5500)
    return () => clearTimeout(timer)
  }, [notification])
  useEffect(() => {
    document.title = user
      ? `Směny · ${[...adminItems, ...staffItems].find(([id]) => id === (parents[route.name] || route.name))?.[1] || 'Plánování personálu'}`
      : 'Směny · Přihlášení'
  }, [route.name, user])
  if (!user) return <Login onLogin={login} busy={busy} error={loginError} />
  if (!data)
    return (
      <WorkspaceConnection
        user={user}
        busy={busy}
        error={workspaceError}
        actionError={error}
        onRetry={retryWorkspace}
        onLogout={logout}
      />
    )
  const admin = user.role === 'admin'
  const onProfile = (person) =>
    navigate('profile', { id: person.id, returnTo: route })
  const onReport = () => setReport(true)
  async function onSwap(shift) { // nejdrive si z API vyzadam platne dvojice pro vymenu a az potom otevru vyber.
    const result = await perform('findSwapCandidates', { shiftId: shift.id })
    if (result) navigate('swap-create', { shift, candidates: result.data })
  }
  const common = {
    data,
    user,
    navigate,
    perform,
    refresh,
    busy,
    notify,
    onProfile,
    onReport,
    onSwap,
  }
  let page
  switch (route.name) {
    case 'overview':
      page = <SchedulesPage {...common} overview />
      break
    case 'schedules':
      page = <SchedulesPage {...common} {...route.params} />
      break
    case 'day':
      page = <DayPage {...common} {...route.params} />
      break
    case 'employees':
      page = admin && <EmployeesPage {...common} />
      break
    case 'employee':
      page = admin && <EmployeeForm {...common} {...route.params} />
      break
    case 'requests':
      page = <RequestsPage {...common} />
      break
    case 'request':
      page = <RequestForm {...common} {...route.params} />
      break
    case 'generation':
      page = admin && <GenerationPage {...common} />
      break
    case 'swaps':
      page = <SwapsPage {...common} />
      break
    case 'swap-create':
      page = !admin && <SwapCreatePage {...common} {...route.params} />
      break
    case 'swap-detail':
      page = !admin && <SwapDetailPage {...common} {...route.params} />
      break
    case 'settings':
      page = admin && <SettingsPage {...common} />
      break
    case 'export':
      page = <ExportPage {...common} />
      break
    case 'profile':
      page = <ProfilePage {...common} {...route.params} onLogout={logout} />
      break
  }
  return (
    <div className="min-h-dvh bg-white font-sans text-ink selection:bg-brand-soft selection:text-brand">
      <a
        href="#main-content"
        className="sr-only fixed top-3 left-3 z-50 rounded-lg bg-brand px-5 py-3 text-white focus:not-sr-only"
      >
        Přejít na obsah
      </a>
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-[236px] border-r border-line/60 bg-canvas lg:block print:hidden">
        <Sidebar
          user={user}
          route={route}
          navigate={navigate}
          onLogout={logout}
          busy={busy}
        />
      </aside>
      <div className="lg:pl-[236px] print:pl-0">
        <div className="flex min-h-14 flex-wrap items-center justify-between gap-3 border-b border-line/60 px-5 py-2 sm:px-9 print:hidden">
          <div className="flex items-center gap-3">
            <button
              className="rounded-lg p-2 text-muted outline-none hover:bg-canvas focus-visible:ring-2 focus-visible:ring-brand lg:hidden"
              aria-label="Otevřít navigaci"
              onClick={() => setMobileMenu(true)}
            >
              <Icon name="menu" />
            </button>
            {isDemo ? (
              <span className="flex items-center gap-2 text-xs text-muted">
                <span className="size-1.5 rounded-full bg-brand" />
                Ukázková data
                <span className="hidden text-muted/60 sm:inline">
                  · leden 2027
                </span>
              </span>
            ) : (
              <span className="text-xs text-muted">Plánování personálu</span>
            )}
          </div>
          {isDemo ? (
            <label className="flex items-center gap-2 text-xs text-muted">
              <Icon name="swap" className="size-3.5" />
              <span className="hidden sm:inline">Vyzkoušet účet</span>
              <select
                aria-label="Přepnout ukázkový účet"
                value={user.id}
                disabled={busy}
                onChange={(e) => {
                  const account = demoAccounts.find(
                    (p) => p.id === e.target.value,
                  )
                  if (account)
                    login({ email: account.email, password: 'demo123' })
                }}
                className="max-w-36 rounded-md bg-canvas px-2 py-2 text-xs font-medium text-ink outline-none focus-visible:ring-2 focus-visible:ring-brand disabled:opacity-40 sm:max-w-48"
              >
                {!demoAccounts.some((p) => p.id === user.id) && (
                  <option value={user.id}>{user.name}</option>
                )}
                {demoAccounts.map((person) => (
                  <option key={person.id} value={person.id}>
                    {person.name} ·{' '}
                    {person.role === 'admin' ? 'vedení' : 'personál'}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <Badge tone="blue">{admin ? 'Vedení' : 'Personál'}</Badge>
          )}
        </div>
        <main
          id="main-content"
          tabIndex={-1}
          aria-busy={busy}
          className="mx-auto max-w-[1536px] px-5 py-7 outline-none sm:px-9 sm:py-9 xl:px-11 print:max-w-none print:p-0"
        >
          {error && (
            <div role="alert" className="mb-6 print:hidden">
              <Notice tone="red">
                <div className="flex flex-wrap items-center gap-3">
                  <span>{error}</span>
                  <button
                    className="font-semibold underline underline-offset-4"
                    onClick={() => setError('')}
                  >
                    Zavřít
                  </button>
                </div>
              </Notice>
            </div>
          )}
          <div
            key={`${route.name}-${route.params.id || route.params.date || ''}`}
            className="motion-safe:transition-[opacity,transform] motion-safe:duration-200 motion-safe:starting:translate-y-1 motion-safe:starting:opacity-0"
          >
            {page || (
              <Notice>Tato obrazovka není dostupná pro tvůj účet.</Notice>
            )}
          </div>
        </main>
      </div>
      {mobileMenu && (
        <Dialog title="Směny · navigace" onClose={() => setMobileMenu(false)}>
          <Sidebar
            user={user}
            route={route}
            navigate={navigate}
            onLogout={logout}
            busy={busy}
            compact
          />
        </Dialog>
      )}
      {report && (
        <Dialog
          title="Oprava vlastních údajů"
          onClose={() => setReport(false)}
        >
          <p className="text-sm leading-relaxed text-muted">
            Opravu dovolené, dostupnosti nebo profesních údajů řeší vedení.
            Předej mu, který údaj je chybný a jak má správně vypadat, způsobem
            domluveným ve vaší nemocnici.
          </p>
          <div className="mt-5">
            <Notice>
              Toto okno žádnou zprávu neodesílá. Samostatný systém oznámení
              není součástí návrhu.
            </Notice>
          </div>
          <Button className="mt-6" onClick={() => setReport(false)}>
            Rozumím
          </Button>
        </Dialog>
      )}
      <div
        aria-live="polite"
        aria-atomic="true"
        className="fixed right-4 bottom-5 left-4 z-50 flex justify-end pointer-events-none sm:left-auto print:hidden"
      >
        {notification && (
          <div className="pointer-events-auto flex max-w-md items-start gap-3 rounded-xl bg-ink px-5 py-4 text-sm text-white shadow-lg motion-safe:transition motion-safe:starting:translate-y-2 motion-safe:starting:opacity-0">
            <Icon name="check" className="mt-0.5 size-4 text-emerald-300" />
            <span className="flex-1 leading-relaxed">{notification}</span>
            <button
              aria-label="Zavřít oznámení"
              onClick={() => setNotification('')}
              className="rounded p-0.5 text-white/70 hover:text-white focus-visible:outline-2 focus-visible:outline-white"
            >
              <Icon name="close" className="size-4" />
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
