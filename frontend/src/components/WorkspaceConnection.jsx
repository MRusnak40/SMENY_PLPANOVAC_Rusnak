import { Avatar, Button, Card, Icon, Notice } from './ui'

export function WorkspaceConnection({
  user,
  busy,
  error,
  actionError,
  onRetry,
  onLogout,
}) {
  const pending = error?.status === 501
  return (
    <main className="flex min-h-dvh items-center justify-center bg-canvas p-5 text-ink">
      <Card className="w-full max-w-xl p-7 sm:p-9">
        <div className="mb-7 flex items-center gap-3">
          <Avatar name={user.name} />
          <div>
            <p className="font-semibold">{user.name}</p>
            <p className="text-sm text-muted">
              Přihlášení k serveru je aktivní.
            </p>
          </div>
        </div>
        <h1 className="text-xl font-semibold">
          {busy
            ? 'Načítám pracovní data…'
            : pending
              ? 'Server zatím neposkytuje pracovní data'
              : 'Pracovní data se nepodařilo načíst'}
        </h1>
        <div className="my-5" role={busy ? 'status' : 'alert'}>
          {busy ? (
            <p className="flex items-center gap-3 text-sm text-muted">
              <Icon name="cpu" className="size-5 motion-safe:animate-pulse" />
              Čekám na odpověď serveru.
            </p>
          ) : (
            <Notice tone={pending ? 'amber' : 'red'}>
              {pending
                ? 'Přihlášení proběhlo úspěšně. Načítání rozpisů a dalších dat na serveru ještě není dokončené.'
                : error?.message ||
                  'Zkontroluj připojení k serveru a zkus načtení znovu.'}
            </Notice>
          )}
        </div>
        {!busy && actionError && actionError !== error?.message && (
          <div className="mb-5" role="alert">
            <Notice tone="red">{actionError}</Notice>
          </div>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Button disabled={busy} onClick={onRetry} icon="restart">
            Načíst znovu
          </Button>
          <Button disabled={busy} variant="secondary" onClick={onLogout}>
            Odhlásit se
          </Button>
          {user.role === 'admin' && (
            <a
              className="rounded px-2 py-2 text-sm text-brand underline underline-offset-4 focus-visible:outline-2"
              href={`${import.meta.env.BASE_URL}logs`}
            >
              Otevřít logy
            </a>
          )}
        </div>
      </Card>
    </main>
  )
}
