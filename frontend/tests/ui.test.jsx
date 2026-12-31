import assert from 'node:assert/strict'
import { test } from 'node:test'
import { renderToStaticMarkup } from 'react-dom/server'
import { SettingsPage } from '../src/pages/Settings'
import { EmployeeForm } from '../src/pages/Employees'
import { ExportPage } from '../src/pages/Export'
import {
  LimitRulesEditor,
  CooperationEditor,
} from '../src/components/PlanningRules'
import { defaultSettings } from '../src/lib/planning'

const noop = () => {}
const data = {
  employees: [],
  schedules: [],
  planning: { month: '2027-02' },
  settings: null,
}

test('first settings entry renders an editable configuration without pretending it is saved', () => {
  const html = renderToStaticMarkup(
    <SettingsPage data={data} navigate={noop} perform={noop} busy={false} />,
  )
  assert.ok(html.includes('Nastavení ještě není uložené'))
  assert.ok(html.includes('Souběžné týdenní'))
  assert.ok(html.includes('Bez kvalifikačního minima'))
})

test('employee creation enforces eight characters and exposes individual exceptions', () => {
  const html = renderToStaticMarkup(
    <EmployeeForm
      data={data}
      id="new"
      navigate={noop}
      perform={noop}
      busy={false}
    />,
  )
  assert.ok(html.includes('minLength="8"') || html.includes('minlength="8"'))
  assert.ok(html.includes('Časová pravidla spolupráce'))
})

test('advanced editors expose weekly and period scope plus ANY-of cooperation', () => {
  const html = renderToStaticMarkup(
    <>
      <LimitRulesEditor
        value={[
          { scope: 'week', minDay: 1 },
          { scope: 'period', maxTotal: 10 },
        ]}
        onChange={noop}
      />
      <CooperationEditor
        value={[
          {
            relationType: 'required',
            shiftType: 'both',
            enabled: true,
            weekdays: [0],
            colleagueIds: ['2'],
          },
        ]}
        onChange={noop}
        employees={[{ id: '2', name: 'Test Colleague' }]}
      />
    </>,
  )
  assert.ok(html.includes('Za celé období'))
  assert.ok(html.includes('Alespoň jeden z vybraných kolegů'))
  assert.ok(html.includes('Test Colleague'))
})

test('PDF export table contains weekdays, dates, shift hours and staff names', () => {
  const workspace = {
    ...data,
    employees: [{ id: '2', name: 'Test Colleague' }],
    schedules: [
      {
        id: '1',
        month: '2027-02',
        name: 'Published',
        status: 'published',
        shifts: [
          { date: '2027-02-01', type: 'day', employeeIds: ['2'] },
          { date: '2027-02-01', type: 'night', employeeIds: [] },
        ],
      },
    ],
    settings: defaultSettings,
  }
  const html = renderToStaticMarkup(<ExportPage data={workspace} />)
  for (const text of [
    'Datum',
    'pondělí',
    '07:00–19:00',
    '19:00–07:00',
    'Test Colleague',
  ])
    assert.ok(html.includes(text), text)
})
