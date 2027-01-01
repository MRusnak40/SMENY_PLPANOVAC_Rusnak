import { useState } from 'react'
import { dateLabel, monthLabel, monthsAround } from '../lib/dates'
import { overlapsMonth } from '../lib/planning'
import {
  Badge,
  Button,
  Card,
  Check,
  Empty,
  Field,
  Icon,
  Input,
  Notice,
  PageHeader,
  SectionTitle,
  Select,
  Status,
  Table,
} from '../components/ui'
// prepinace meni zobrazeny seznam; vlastnictvi pozadavku a uzaverku vynucuje backend.
export function RequestsPage({
  data,
  user,
  navigate,
  perform,
  busy,
  onReport,
}) {
  const admin = user.role === 'admin'
  const [tab, setTab] = useState('all')
  const [employee, setEmployee] = useState('all')
  const [month, setMonth] = useState(data.planning.month)
  const base = data.requests.filter(
    (r) =>
      overlapsMonth(r.from, r.to, month) &&
      (employee === 'all' || r.employeeId === employee),
  )
  const filtered = base.filter(
    (r) =>
      tab === 'all' ||
      (tab === 'pending'
        ? ['pending', 'draft'].includes(r.status)
        : !['pending', 'draft'].includes(r.status)),
  )
  const closed = data.planning.closed || month < data.planning.month
  return (
    <>
      <PageHeader
        title={admin ? 'Požadavky' : 'Moje požadavky'}
        description={
          admin
            ? 'Dostupnost, dovolené a preference zaměstnanců'
            : 'Moje dostupnost, dovolená a preference'
        }
      >
        {
          <Button
            icon="plus"
            disabled={!admin && closed}
            onClick={() => navigate('request', { id: 'new' })}
          >
            Nový požadavek
          </Button>
        }
      </PageHeader>
      <div className="mb-6 flex flex-wrap items-end gap-5">
        <Field label="Plánované období" className="w-48">
          <Select value={month} onChange={(e) => setMonth(e.target.value)}>
            {monthsAround(data.planning.month).map((m) => (
              <option key={m} value={m}>
                {monthLabel(m)}
              </option>
            ))}
          </Select>
        </Field>
        {admin && (
          <Field label="Zaměstnanec" className="w-56">
            <Select
              value={employee}
              onChange={(e) => setEmployee(e.target.value)}
            >
              <option value="all">Všichni zaměstnanci</option>
              {data.employees.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </Field>
        )}
        <span className="pb-2">
          <Badge tone={closed ? 'gray' : 'amber'}>
            {closed
              ? 'Po uzávěrce'
              : `Uzávěrka ${dateLabel(data.planning.cutoff)}`}
          </Badge>
        </span>
      </div>
      {closed && !admin && (
        <div className="mb-5">
          <Notice>
            Po uzávěrce už nelze měnit požadavky. O platnou výměnu směny můžeš
            požádat v kalendáři.
          </Notice>
        </div>
      )}
      {admin && (
        <div
          role="group"
          aria-label="Stav požadavků"
          className="mb-6 flex gap-1 border-b border-line"
        >
          {[
            ['all', 'Vše'],
            ['pending', 'Nevyřízené'],
            ['done', 'Vyřízené'],
          ].map(([key, label]) => (
            <button
              key={key}
              aria-pressed={tab === key}
              onClick={() => setTab(key)}
              className={`min-h-11 border-b-2 px-4 text-sm font-medium outline-none focus-visible:ring-2 focus-visible:ring-brand ${tab === key ? 'border-brand text-brand' : 'border-transparent text-muted hover:text-ink'}`}
            >
              {label}{' '}
              <span className="ml-1 text-xs">
                (
                {
                  base.filter(
                    (r) =>
                      key === 'all' ||
                      (key === 'pending'
                        ? ['pending', 'draft'].includes(r.status)
                        : !['pending', 'draft'].includes(r.status)),
                  ).length
                }
                )
              </span>
            </button>
          ))}
        </div>
      )}
      {filtered.length ? (
        <Table
          headings={
            admin
              ? ['Zaměstnanec', 'Požadavek', 'Datum / období', 'Stav', 'Akce']
              : ['Typ', 'Období', 'Stav', 'Akce']
          }
        >
          {filtered.map((request) => (
            <tr key={request.id}>
              {admin && (
                <td className="font-medium">
                  {
                    data.employees.find((p) => p.id === request.employeeId)
                      ?.name
                  }
                </td>
              )}
              <td>
                <span className="font-medium">{request.type}</span>
                {request.colleagueId && (
                  <span className="mt-1 block text-xs text-muted">
                    {
                      data.employees.find((p) => p.id === request.colleagueId)
                        ?.name
                    }
                  </span>
                )}
                {request.recurring && (
                  <span className="mt-1 block text-xs text-muted">
                    Opakující se omezení
                  </span>
                )}
              </td>
              <td className="text-muted">
                {dateLabel(request.from)}
                {request.from !== request.to && ` – ${dateLabel(request.to)}`}
              </td>
              <td>
                <Status value={request.status} />
              </td>
              <td>
                <div className="flex items-center gap-3">
                  {admin && request.status === 'pending' && (
                    <Button
                      variant="secondary"
                      className="min-h-8 px-3 text-xs"
                      disabled={busy}
                      onClick={() =>
                        perform(
                          'decideRequest',
                          { id: request.id, status: 'approved' },
                          'Požadavek byl schválen.',
                        )
                      }
                    >
                      Schválit
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    className="px-0"
                    onClick={() =>
                      navigate('request', {
                        id: request.id,
                        readOnly: !admin && closed,
                      })
                    }
                  >
                    Detail
                    <Icon name="arrow" className="size-4" />
                  </Button>
                </div>
              </td>
            </tr>
          ))}
        </Table>
      ) : (
        <Card>
          <Empty
            title="Žádné požadavky"
            description="V tomto období a zvoleném filtru zatím nejsou žádné požadavky."
          />
        </Card>
      )}
      {!admin && (
        <div className="mt-6 flex flex-wrap gap-3">
          <Button
            disabled={
              busy || closed || !base.some((r) => r.status === 'draft')
            }
            onClick={() =>
              perform(
                'submitRequests',
                undefined,
                'Požadavky byly odeslány vedení.',
              )
            }
            icon="check"
          >
            Odeslat požadavky
          </Button>
          <Button variant="secondary" onClick={onReport}>
            Upozornit na chybu
          </Button>
        </div>
      )}
    </>
  )
}



// ****************************************************************************
// *** povinne [p03] | pozadavky personalu ***
// - createRequest a updateRequest smeruji do backend/services/requests.py.
// - check_target na serveru overi vlastnictvi a uzaverku.
// ****************************************************************************
// novy pozadavek vychazi z vybraneho obdobi; pri uprave pouziji ulozene hodnoty.
export function RequestForm({
  data,
  user,
  id,
  navigate,
  perform,
  busy,
  readOnly = false,
}) {
  const original = data.requests.find((r) => r.id === id)
  const [form, setForm] = useState(
    original || {
      type: 'Dovolená',
      from: data.planning.from || `${data.planning.month}-01`,
      to: data.planning.from || `${data.planning.month}-01`,
      shiftType: 'both',
      recurring: false,
      recurringDays: [],
      colleagueId: data.employees.find((p) => p.id !== user.id)?.id || '',
      status: 'draft',
      employeeId:
        user.role === 'admin' ? data.employees[0]?.id || '' : user.id,
    },
  )
  const change = (key, value) => setForm((f) => ({ ...f, [key]: value }))
  const admin = user.role === 'admin'
  const closed =
    readOnly ||
    (!admin &&
      (data.planning.closed || form.from.slice(0, 7) < data.planning.month))
  async function submit(event) { // formular odeslu jako saveRequest; na seznam prejdu az po uspesnem potvrzeni API.
    event.preventDefault()
    if (await perform('saveRequest', form, 'Požadavek byl uložen.'))
      navigate('requests')
  }
  if (id !== 'new' && !original) return <Empty title="Požadavek nenalezen" />
  return (
    <>
      <PageHeader
        title={original ? 'Detail požadavku' : 'Nový požadavek'}
        description={
          admin
            ? `Oprava údajů · ${data.employees.find((p) => p.id === form.employeeId)?.name}`
            : monthLabel(data.planning.month)
        }
      />
      <form onSubmit={submit} className="max-w-2xl">
        <Card className="space-y-6 p-6">
          <SectionTitle>
            {original ? 'Údaje požadavku' : 'Dostupnost a preference'}
          </SectionTitle>
          <fieldset disabled={closed} className="space-y-5">
            {admin && (
              <Field label="Zaměstnanec">
                <Select
                  required
                  disabled={Boolean(original)}
                  value={form.employeeId}
                  onChange={(e) => {
                    change('employeeId', e.target.value)
                    if (form.colleagueId === e.target.value)
                      change('colleagueId', '')
                  }}
                >
                  <option value="">Vyber zaměstnance</option>
                  {data.employees.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </Select>
              </Field>
            )}
            <Field label="Typ požadavku">
              <Select
                value={form.type}
                onChange={(e) => change('type', e.target.value)}
              >
                {[
                  'Dovolená',
                  'Dostupnost',
                  'Nedostupnost',
                  'Preference denní',
                  'Preference noční',
                  'Preferovaná spolupráce',
                ].map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </Select>
            </Field>
            <div className="grid gap-5 sm:grid-cols-2">
              <Field label="Od">
                <Input
                  type="date"
                  required
                  min={
                    !admin
                      ? data.planning.from || `${data.planning.month}-01`
                      : undefined
                  }
                  max={!admin ? data.planning.to || undefined : undefined}
                  value={form.from}
                  onChange={(e) => {
                    change('from', e.target.value)
                    if (e.target.value > form.to) change('to', e.target.value)
                  }}
                />
              </Field>
              <Field label="Do">
                <Input
                  type="date"
                  required
                  min={form.from}
                  max={!admin ? data.planning.to || undefined : undefined}
                  value={form.to}
                  onChange={(e) => change('to', e.target.value)}
                />
              </Field>
            </div>
            {form.type === 'Preferovaná spolupráce' ? (
              <Field label="Preferovaný kolega">
                <Select
                  value={
                    form.colleagueId === form.employeeId
                      ? ''
                      : form.colleagueId || ''
                  }
                  required
                  onChange={(e) => change('colleagueId', e.target.value)}
                >
                  <option value="">Vyber kolegu</option>
                  {data.employees
                    .filter((p) => p.id !== form.employeeId)
                    .map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                </Select>
              </Field>
            ) : (
              <Field label="Typ směny">
                <Select
                  value={form.shiftType}
                  onChange={(e) => change('shiftType', e.target.value)}
                >
                  <option value="both">Denní i noční</option>
                  <option value="day">Denní</option>
                  <option value="night">Noční</option>
                </Select>
              </Field>
            )}
            <Check
              label="Opakující se omezení"
              checked={Boolean(form.recurring)}
              onChange={(v) => change('recurring', v)}
            />
            {form.recurring && (
              <div className="flex flex-wrap gap-3">
                {[
                  'Pondělí',
                  'Úterý',
                  'Středa',
                  'Čtvrtek',
                  'Pátek',
                  'Sobota',
                  'Neděle',
                ].map((day, i) => (
                  <Check
                    key={day}
                    label={day}
                    checked={(form.recurringDays || []).includes(i)}
                    onChange={(checked) =>
                      change(
                        'recurringDays',
                        checked
                          ? [...(form.recurringDays || []), i]
                          : form.recurringDays.filter((d) => d !== i),
                      )
                    }
                  />
                ))}
              </div>
            )}
            {admin && (
              <Field label="Stav">
                <Select
                  value={form.status}
                  onChange={(e) => change('status', e.target.value)}
                >
                  <option value="draft">Připraveno</option>
                  <option value="pending">Čeká na potvrzení</option>
                  <option value="recorded">Evidováno</option>
                  <option value="approved">Schváleno</option>
                  <option value="rejected">Zamítnuto</option>
                </Select>
              </Field>
            )}
          </fieldset>
          <Notice>
            {closed
              ? 'Období je uzavřené. Pro opravu kontaktuj vedení.'
              : 'Preference je nezávazná. Nahlášená nedostupnost je závazná.'}
          </Notice>
        </Card>
        <div className="mt-6 flex justify-between gap-4">
          <Button variant="secondary" onClick={() => navigate('requests')}>
            Zpět
          </Button>
          <Button type="submit" disabled={busy || closed} icon="check">
            {busy
              ? 'Ukládání…'
              : admin
                ? 'Uložit opravu'
                : 'Uložit požadavek'}
          </Button>
        </div>
      </form>
    </>
  )
}
