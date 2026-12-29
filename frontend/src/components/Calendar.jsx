import {
  calendarDays,
  monthLabel,
  shiftLabel,
  shiftTime,
  weekdays,
  dateLabel,
} from '../lib/dates'
import { Card, Icon, IconButton, EmployeeRow, Button, SectionTitle } from './ui'

export function Calendar({
  month,
  onMonth,
  selected,
  onSelect,
  schedule,
  user,
  personal = false,
}) {
  function move(delta) {
    const date = new Date(`${month}-15T12:00:00`)
    date.setMonth(date.getMonth() + delta)
    onMonth(
      `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`,
    )
  }
  return (
    <Card className="p-4 sm:p-6">
      <div className="mb-6 flex items-center justify-between">
        <h2 className="text-lg font-semibold capitalize">
          {monthLabel(month)}
        </h2>
        <div className="flex gap-2">
          <IconButton
            icon="back"
            label="Předchozí měsíc"
            onClick={() => move(-1)}
          />
          <IconButton
            icon="arrow"
            label="Další měsíc"
            onClick={() => move(1)}
          />
        </div>
      </div>
      <div className="grid grid-cols-7 gap-1">
        {weekdays.map((day) => (
          <span key={day} className="pb-3 text-center text-xs text-muted">
            {day}
          </span>
        ))}
        {calendarDays(month).map((day) => {
          const shifts =
            schedule?.shifts.filter(
              (s) =>
                s.date === day.date &&
                (!personal || s.employeeIds.includes(user.id)),
            ) || []
          return (
            <button
              type="button"
              key={day.date}
              aria-label={`${dateLabel(day.date, true)}${shifts.length ? `, ${shifts.map((s) => shiftLabel(s.type)).join(', ')}` : ''}`}
              aria-pressed={selected === day.date}
              disabled={!day.current}
              onClick={() => onSelect(day.date)}
              className={`group flex min-h-12 flex-col items-center justify-center gap-1.5 rounded-lg text-sm outline-none focus-visible:ring-2 focus-visible:ring-brand sm:min-h-[52px] motion-safe:transition-colors ${selected === day.date ? 'bg-brand-soft font-semibold text-brand ring-1 ring-brand/10' : !day.current ? 'text-muted/45' : 'text-ink hover:bg-canvas'} `}
            >
              <span>{day.day}</span>
              <span className="flex h-1.5 items-center gap-1.5">
                {shifts.map((s) => (
                  <span
                    key={s.id}
                    className={`size-1.5 rounded-full ${s.type === 'day' ? 'bg-brand' : 'bg-night'}`}
                  />
                ))}
              </span>
            </button>
          )
        })}
      </div>
      <div className="mt-5 flex gap-5 border-t border-line/60 pt-4 text-xs text-muted">
        <span className="flex items-center gap-2">
          <span className="size-2 rounded-full bg-brand" />
          {personal ? 'Moje denní' : 'Denní'}
        </span>
        <span className="flex items-center gap-2">
          <span className="size-2 rounded-full bg-night" />
          {personal ? 'Moje noční' : 'Noční'}
        </span>
      </div>
    </Card>
  )
}
export function DaySummary({ date, schedule, employees, onProfile, onDetail }) {
  const shifts = schedule?.shifts.filter((s) => s.date === date) || []
  return (
    <Card className="p-5 sm:p-6">
      <SectionTitle
        aside={
          onDetail && (
            <Button
              variant="ghost"
              onClick={onDetail}
              className="min-h-8 px-2 text-xs"
            >
              Detail dne
              <Icon name="arrow" className="size-3" />
            </Button>
          )
        }
      >
        <span className="block first-letter:uppercase">
          {dateLabel(date, true)}
        </span>
      </SectionTitle>
      {!shifts.length ? (
        <p className="py-4 text-sm text-muted">
          Pro tento den není dostupný rozpis.
        </p>
      ) : (
        <div className="divide-y divide-line/70">
          {shifts.map((shift) => (
            <div
              key={shift.id}
              className="flex flex-wrap items-start gap-x-6 gap-y-3 py-4 first:pt-0 last:pb-0"
            >
              <div className="flex w-20 shrink-0 items-center gap-2 text-sm font-semibold">
                <Icon
                  name={shift.type === 'day' ? 'sun' : 'moon'}
                  className={`size-4 ${shift.type === 'day' ? 'text-brand' : 'text-night'}`}
                />
                {shiftLabel(shift.type)}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap gap-x-6 gap-y-2">
                  {shift.employeeIds.map((id) => {
                    const person = employees.find((p) => p.id === id)
                    return (
                      person && (
                        <button
                          key={id}
                          onClick={() => onProfile(person)}
                          className="text-left text-sm font-medium text-brand underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-brand"
                        >
                          {person.name}
                        </button>
                      )
                    )
                  })}
                </div>
                <p className="mt-1.5 text-xs text-muted">
                  {shiftTime(shift.type)}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}
export function DayDetail({
  date,
  schedule,
  employees,
  user,
  onProfile,
  onEdit,
  onSwap,
}) {
  const shifts = schedule?.shifts.filter((s) => s.date === date) || []
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {shifts.map((shift) => (
        <Card key={shift.id} className="p-6">
          <SectionTitle>
            <span className="flex items-center gap-3">
              <Icon
                name={shift.type === 'day' ? 'sun' : 'moon'}
                className="size-5 text-brand"
              />
              {shiftLabel(shift.type)}
              <span className="text-sm font-normal text-muted">
                {shiftTime(shift.type)}
              </span>
            </span>
          </SectionTitle>
          <div className="space-y-3">
            {shift.employeeIds.map((id) => {
              const person = employees.find((p) => p.id === id)
              return (
                person && (
                  <EmployeeRow
                    key={id}
                    person={person}
                    onClick={() => onProfile(person)}
                  />
                )
              )
            })}
          </div>
          {user.role === 'admin' ? (
            <Button
              variant="secondary"
              onClick={() => onEdit(shift)}
              className="mt-6"
            >
              Upravit obsazení
            </Button>
          ) : (
            shift.employeeIds.includes(user.id) && (
              <Button
                onClick={() => onSwap(shift)}
                icon="swap"
                className="mt-6"
              >
                Vyměnit směnu
              </Button>
            )
          )}
        </Card>
      ))}
    </div>
  )
}
