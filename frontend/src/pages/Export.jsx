import { useState } from 'react'
import { dateLabel, monthLabel, monthsAround } from '../lib/dates'
import { isDemo } from '../services/api'
import { scheduleMonths, schedulesForMonth } from '../lib/planning'
import {
  Button,
  Card,
  Empty,
  Field,
  Notice,
  PageHeader,
  Select,
} from '../components/ui'



// ****************************************************************************
// *** vlastni [v08.07] | tabulkovy export ***
// - window.print otevre tiskovy dialog; uzivatel zvoli ulozeni do pdf.
// - tabulka obsahuje den, datum, casy a jmena denni i nocni smeny.
// ****************************************************************************
// tabulku skladam z vybraneho rozpisu; PDF vytvori tiskovy dialog prohlizece.
export function ExportPage({ data }) {
  const [month, setMonth] = useState(
    data.schedules[0]?.month || data.planning.month,
  )
  const schedules = schedulesForMonth(data.schedules, month)
  const [selectedId, setSelectedId] = useState('')
  const schedule =
    schedules.find((s) => s.id === selectedId) ||
    schedules.find((s) => s.status === 'published') ||
    schedules[0]
  const days = [...new Set(schedule?.shifts.map((s) => s.date) || [])].sort() // radky exportu seradim podle skutecnych dat smen, nikoli podle poradoveho cisla dne.
  const names = (date, type) =>
    schedule.shifts
      .find((s) => s.date === date && s.type === type)
      ?.employeeIds.map(
        (id) =>
          data.employees.find((p) => p.id === id)?.name ||
          'Neznámý zaměstnanec',
      )
      .join(', ') || '—'
  return (
    <>
      <div className="print:hidden">
        <PageHeader
          title="Export PDF"
          description="Nastavení a náhled tabulkového exportu"
        >
          <Button
            icon="download"
            disabled={!schedule}
            onClick={() => window.print()}
          >
            Tisk / uložit PDF
          </Button>
        </PageHeader>
        <div className="mb-6 flex flex-wrap gap-5">
          <Field label="Období" className="w-48">
            <Select value={month} onChange={(e) => setMonth(e.target.value)}>
              {[
                ...new Set([
                  ...monthsAround(data.planning.month),
                  ...scheduleMonths(data.schedules),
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
          <Field label="Rozpis" className="w-64">
            <Select
              disabled={!schedule}
              value={schedule?.id || ''}
              onChange={(e) => setSelectedId(e.target.value)}
            >
              {!schedules.length && <option value="">Žádný rozpis</option>}
              {schedules.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} {s.status === 'draft' ? '· návrh' : ''}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <div className="mb-6">
          <Notice>
            V dialogu tisku vyber „Uložit jako PDF“. Export se připravuje přímo
            v prohlížeči.
          </Notice>
        </div>
      </div>
      {schedule ? (
        <Card className="overflow-hidden print:overflow-visible print:border-0">
          <div className="border-b border-line px-6 py-5">
            <p className="mb-2 text-xs text-muted print:hidden">
              Náhled PDF · {days.length} dní
            </p>
            <h2 className="text-lg font-semibold">
              Rozpis směn ·{' '}
              <span className="capitalize">{monthLabel(month)}</span>
            </h2>
            {isDemo && (
              <p className="mt-2 text-xs text-muted">
                Ukázková data · {schedule.name}
              </p>
            )}
          </div>
          <div className="overflow-x-auto print:overflow-visible">
            <table className="w-full min-w-[680px] text-left text-sm print:min-w-0 print:text-[10px]">
              <thead className="bg-canvas text-xs text-muted print:table-header-group">
                <tr>
                  {[
                    'Den',
                    'Datum',
                    'Denní (07:00–19:00)',
                    'Noční (19:00–07:00)',
                  ].map((h) => (
                    <th
                      key={h}
                      className="px-5 py-4 font-medium print:px-2 print:py-2"
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {days.map((date) => (
                  <tr
                    key={date}
                    className="break-inside-avoid even:bg-canvas/30"
                  >
                    <td className="px-5 py-4 capitalize print:px-2 print:py-2">
                      {new Date(`${date}T12:00:00`).toLocaleDateString(
                        'cs-CZ',
                        { weekday: 'long' },
                      )}
                    </td>
                    <td className="px-5 py-4 whitespace-nowrap text-muted print:px-2 print:py-2">
                      {dateLabel(date)}
                    </td>
                    <td className="px-5 py-4 print:px-2 print:py-2">
                      {names(date, 'day')}
                    </td>
                    <td className="px-5 py-4 print:px-2 print:py-2">
                      {names(date, 'night')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <Card>
          <Empty
            title="Žádný rozpis k exportu"
            description="Vyber jiné období nebo počkej na zveřejnění rozpisu."
          />
        </Card>
      )}
    </>
  )
}
