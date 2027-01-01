import { useState } from 'react'
import { Calendar, DayDetail, DaySummary } from '../components/Calendar'
import {
  Button,
  Card,
  Check,
  Dialog,
  Empty,
  EmployeeRow,
  Field,
  Icon,
  Notice,
  PageHeader,
  SectionTitle,
  Select,
  Status,
} from '../components/ui'
import { dateLabel, monthLabel, shiftLabel, shiftTime } from '../lib/dates'
import { isDemo } from '../services/api'
import { scheduleMonths, schedulesForMonth, todayInPrague } from '../lib/planning'



// ****************************************************************************
// *** povinne [p08.01] | nalezene a zverejnene rozpisy ***
// - pracovni prostor nacita backend/services/workspace.py -> get_workspace.
// - pro personal server vybere jen zverejnene rozpisy.
// ****************************************************************************
// kalendar skladam z rozpisu ve workspace a mohu prepnout osobni nebo cely pohled.
export function SchedulesPage({
  data,
  user,
  navigate,
  onProfile,
  overview = false,
  scheduleId,
}) {
  const initial =
    data.schedules.find((s) => s.id === scheduleId) ||
    data.schedules.find((s) => s.status === 'published') ||
    data.schedules[0]
  const [month, setMonth] = useState(initial?.month || data.planning.month)
  const [selected, setSelected] = useState(
    `${initial?.month || data.planning.month}-13`,
  )
  const [chosenId, setChosenId] = useState(initial?.id)
  const [personal, setPersonal] = useState(user.role !== 'admin' && overview)
  const schedules = schedulesForMonth(data.schedules, month)
  const schedule =
    schedules.find((s) => s.id === chosenId) ||
    schedules.find((s) => s.status === 'published') ||
    schedules[0]
  const admin = user.role === 'admin'
  function changeMonth(value) {
    setMonth(value)
    setSelected(`${value}-01`)
  }
  const upcoming =
    schedule?.shifts
      .filter(
        (s) =>
          s.employeeIds.includes(user.id) &&
          s.date >=
            (data.referenceDate || todayInPrague()),
      )
      .slice(0, 5) || []
  return (
    <>
      <PageHeader
        title={overview ? 'Přehled' : 'Rozpis směn'}
        description={
          overview
            ? admin
              ? 'Plánování směn'
              : 'Moje směny'
            : 'Zveřejněný rozpis všech zaměstnanců'
        }
      >
        {schedule && <Status value={schedule.status} />}
        {!overview && (
          <Button
            variant="secondary"
            icon="download"
            onClick={() => navigate('export')}
          >
            Export PDF
          </Button>
        )}
      </PageHeader>
      {!overview && (
        <div className="mb-6 flex flex-wrap items-end gap-5">
          <Field label="Období" className="w-48">
            <Select value={month} onChange={(e) => changeMonth(e.target.value)}>
              {[
                ...new Set([
                  month,
                  ...scheduleMonths(data.schedules),
                  data.planning.month,
                ]),
              ]
                .sort()
                .map((m) => (
                  <option key={m} value={m}>
                    {monthLabel(m)}
                  </option>
                ))}
            </Select>
          </Field>
          {admin && (
            <Field label="Rozpis" className="w-64">
              <Select
                disabled={!schedules.length}
                value={schedule?.id || ''}
                onChange={(e) => setChosenId(e.target.value)}
              >
                {!schedules.length && <option value="">Žádný rozpis</option>}
                {schedules.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} {s.status === 'draft' ? '· návrh' : ''}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          {!admin && (
            <Check
              label="Pouze moje směny"
              checked={personal}
              onChange={setPersonal}
            />
          )}
        </div>
      )}
      <div
        className={`grid items-start gap-6 ${overview ? 'xl:grid-cols-[minmax(0,1.9fr)_minmax(260px,1fr)]' : 'xl:grid-cols-[minmax(0,1.5fr)_minmax(300px,1fr)]'}`}
      >
        <div className="space-y-5">
          <Calendar
            month={month}
            onMonth={changeMonth}
            selected={selected}
            onSelect={setSelected}
            schedule={schedule}
            user={user}
            personal={personal}
          />
          {overview && (
            <DaySummary
              date={selected}
              schedule={schedule}
              employees={data.employees}
              onProfile={onProfile}
              onDetail={() =>
                navigate('day', { date: selected, scheduleId: schedule?.id })
              }
            />
          )}
        </div>
        {overview && admin ? (
          <aside className="xl:border-l xl:border-line/60 xl:pl-6">
            <SectionTitle
              aside={
                <span className="text-xs text-muted">
                  {data.employees.filter((p) => p.active).length} aktivních
                </span>
              }
            >
              Zaměstnanci
            </SectionTitle>
            <div className="space-y-2.5">
              {data.employees.slice(0, 8).map((person) => (
                <EmployeeRow
                  key={person.id}
                  person={person}
                  onClick={() => onProfile(person)}
                />
              ))}
            </div>
            <Button
              variant="secondary"
              onClick={() => navigate('employees')}
              className="mt-5 w-full"
            >
              Všichni zaměstnanci
            </Button>
          </aside>
        ) : overview ? (
          <aside>
            <SectionTitle>Moje nejbližší směny</SectionTitle>
            <Card className="divide-y divide-line px-5">
              {upcoming.length ? (
                upcoming.map((shift) => (
                  <button
                    key={shift.id}
                    onClick={() => {
                      setSelected(shift.date)
                      navigate('day', {
                        date: shift.date,
                        scheduleId: schedule.id,
                      })
                    }}
                    className="group flex w-full items-center gap-4 py-5 text-left outline-none focus-visible:ring-2 focus-visible:ring-brand"
                  >
                    <span
                      className={`flex size-10 shrink-0 items-center justify-center rounded-lg ${shift.type === 'day' ? 'bg-brand-soft text-brand' : 'bg-violet-50 text-night'}`}
                    >
                      <Icon name={shift.type === 'day' ? 'sun' : 'moon'} />
                    </span>
                    <span className="flex-1">
                      <span className="block text-sm font-medium">
                        {dateLabel(shift.date)}
                      </span>
                      <span className="mt-1 block text-xs text-muted">
                        {shiftLabel(shift.type)} · {shiftTime(shift.type)}
                      </span>
                    </span>
                    <Icon
                      name="arrow"
                      className="size-4 text-muted motion-safe:transition-transform motion-safe:group-hover:translate-x-1"
                    />
                  </button>
                ))
              ) : (
                <p className="py-6 text-sm text-muted">
                  V tomto období nemáš žádné směny.
                </p>
              )}
            </Card>
            <Button
              variant="secondary"
              className="mt-5 w-full"
              onClick={() => navigate('schedules')}
            >
              Celý rozpis
            </Button>
            <div className="mt-5">
              <Notice>
                Požadavky na{' '}
                <span className="capitalize">
                  {monthLabel(data.planning.month)}
                </span>{' '}
                odešli do {dateLabel(data.planning.cutoff)}.
              </Notice>
            </div>
          </aside>
        ) : (
          <aside>
            <DaySummary
              date={selected}
              schedule={schedule}
              employees={data.employees}
              onProfile={onProfile}
              onDetail={() =>
                navigate('day', { date: selected, scheduleId: schedule?.id })
              }
            />
            {!schedule && (
              <div className="mt-5">
                <Notice>
                  V tomto období zatím není {admin ? 'vytvořený' : 'zveřejněný'}{' '}
                  rozpis.
                </Notice>
              </div>
            )}
          </aside>
        )}
      </div>
    </>
  )
}
// detail jednoho dne propojuje denni a nocni smenu s konkretnimi zamestnanci.
export function DayPage({
  data,
  user,
  date,
  scheduleId,
  navigate,
  onProfile,
  onSwap,
  perform,
  busy,
}) {
  const [editing, setEditing] = useState(null)
  const schedule = data.schedules.find((s) => s.id === scheduleId)
  return (
    <>
      <PageHeader title="Detail směny" description={dateLabel(date, true)}>
        <Button
          variant="secondary"
          icon="back"
          onClick={() => navigate('schedules', { scheduleId })}
        >
          Zpět na rozpis
        </Button>
      </PageHeader>
      {schedule ? (
        <DayDetail
          date={date}
          schedule={schedule}
          employees={data.employees}
          user={user}
          onProfile={onProfile}
          onEdit={setEditing}
          onSwap={onSwap}
        />
      ) : (
        <Empty title="Rozpis není dostupný" />
      )}
      {user.role === 'admin' && (
        <div className="mt-6">
          <Notice>
            Změny musí splnit obsazení a všechna aktivní pravidla.
            {isDemo && ' V ukázce se ověřování pravidel neprovádí.'}
          </Notice>
        </div>
      )}
      {editing && (
        <ShiftEditor
          shift={editing}
          data={data}
          busy={busy}
          perform={perform}
          onClose={() => setEditing(null)}
        />
      )}
    </>
  )
}


// ****************************************************************************
// *** vlastni [v09.05 az v09.09] | rucni prirazeni ***
// - updateShift smeruje do backend/services/shifts.py -> update_shift.
// - planning.validate_schedule musi overit cely upraveny rozpis pred ulozenim.
// ****************************************************************************
// editor posila seznam ID zamestnancu; platnost noveho obsazeni znovu overuje backend.
function ShiftEditor({ shift, data, perform, busy, onClose }) {
  const [ids, setIds] = useState(shift.employeeIds)
  async function submit(event) {
    event.preventDefault()
    if (
      await perform(
        'updateShift',
        { id: shift.id, employeeIds: ids },
        'Obsazení bylo uloženo.',
      )
    )
      onClose()
  }
  return (
    <Dialog
      title={`Obsazení · ${shiftLabel(shift.type).toLowerCase()}`}
      onClose={onClose}
    >
      <form onSubmit={submit}>
        <p className="mb-4 text-sm text-muted">
          {dateLabel(shift.date)} · {shiftTime(shift.type)}
        </p>
        <div className="mb-6 space-y-1">
          {data.employees
            .filter((p) => p.active)
            .map((p) => (
              <Check
                key={p.id}
                label={`${p.name} · ${p.profession}`}
                checked={ids.includes(p.id)}
                onChange={(checked) =>
                  setIds(
                    checked ? [...ids, p.id] : ids.filter((id) => id !== p.id),
                  )
                }
              />
            ))}
        </div>
        <div className="flex justify-end gap-3">
          <Button variant="secondary" onClick={onClose}>
            Zpět
          </Button>
          <Button type="submit" disabled={busy}>
            Uložit obsazení
          </Button>
        </div>
      </form>
    </Dialog>
  )
}
