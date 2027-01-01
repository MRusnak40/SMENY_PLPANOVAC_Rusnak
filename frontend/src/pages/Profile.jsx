import { dateLabel } from '../lib/dates'
import {
  Avatar,
  Badge,
  Button,
  Card,
  Empty,
  PageHeader,
  SectionTitle,
} from '../components/ui'



// ****************************************************************************
// *** vlastni [v02.07] | profesni profil ***
// - profil zobrazuje profesi a kvalifikace.
// - profesni udaje vidi vlastnik uctu a vedeni.
// ****************************************************************************
// profesni udaje dostavam z API podle role; u kolegu zustavaji soukrome hodnoty skryte.
export function ProfilePage({
  data,
  user,
  id,
  returnTo,
  navigate,
  onReport,
  onLogout,
}) {
  const own = user.id === id
  const person =
    id === user.id
      ? { ...user, ...data.employees.find((p) => p.id === id) }
      : data.employees.find((p) => p.id === id)
  if (!person) return <Empty title="Profil nenalezen" />
  const requests = data.requests.filter( // dovolenou pro vlastni profil vybiram z pozadavku dostupnych prihlasenemu uzivateli.
    (r) => r.employeeId === id && r.type === 'Dovolená',
  )
  return (
    <>
      <PageHeader
        title={own ? 'Můj profil' : 'Profil zaměstnance'}
        description={own ? 'Vlastní účet a údaje' : undefined}
      />
      <div className="max-w-3xl">
        <div className="mb-8 flex items-center gap-5">
          <Avatar name={person.name} large />
          <div>
            <h2 className="text-2xl font-semibold tracking-tight">
              {person.name}
            </h2>
            <p className="mt-1 text-sm text-muted">{person.profession}</p>
          </div>
        </div>
        <Card className="p-6">
          <SectionTitle>Profesní údaje</SectionTitle>
          <dl className="grid gap-6 text-sm sm:grid-cols-[140px_1fr]">
            <dt className="text-muted">Profese</dt>
            <dd className="font-medium">{person.profession}</dd>
            <dt className="text-muted">Kvalifikace</dt>
            <dd className="flex flex-wrap gap-2">
              {person.qualifications?.length
                ? person.qualifications.map((q) => (
                    <Badge key={q} tone="blue">
                      {q}
                    </Badge>
                  ))
                : 'Dle evidence vedení'}
            </dd>
            {own && (
              <>
                <dt className="text-muted">Přihlašovací e-mail</dt>
                <dd>{person.email}</dd>
              </>
            )}
          </dl>
        </Card>
        {own && user.role === 'staff' && (
          <Card className="mt-6 p-6">
            <SectionTitle>Moje evidované údaje</SectionTitle>
            <dl className="grid gap-5 text-sm sm:grid-cols-[140px_1fr]">
              <dt className="text-muted">Dovolená</dt>
              <dd>
                {requests.length
                  ? requests.map((r) => (
                      <p key={r.id}>
                        {dateLabel(r.from)} – {dateLabel(r.to)}
                      </p>
                    ))
                  : 'Žádná evidovaná dovolená'}
              </dd>
              <dt className="text-muted">Dostupnost</dt>
              <dd>
                <Button
                  variant="ghost"
                  className="min-h-6 p-0"
                  onClick={() => navigate('requests')}
                >
                  Moje požadavky
                </Button>
              </dd>
            </dl>
            <Button variant="secondary" className="mt-6" onClick={onReport}>
              Upozornit vedení na chybu
            </Button>
          </Card>
        )}
        <div className="mt-6 flex flex-wrap justify-between gap-3">
          <Button
            variant="secondary"
            onClick={() =>
              returnTo
                ? navigate(returnTo.name, returnTo.params)
                : navigate('overview')
            }
          >
            Zpět
          </Button>
          {user.role === 'admin' && !own && (
            <Button onClick={() => navigate('employee', { id })}>
              Spravovat zaměstnance
            </Button>
          )}
          {own && (
            <Button variant="ghost" icon="logout" onClick={onLogout}>
              Odhlásit se
            </Button>
          )}
        </div>
      </div>
    </>
  )
}
