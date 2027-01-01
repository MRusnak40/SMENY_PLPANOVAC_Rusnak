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
import { WorkspaceConnection } from '../src/components/WorkspaceConnection'
import Login from '../src/pages/Login'
import { isDemo } from '../src/services/api'

const noop = () => {}
const data = {
  employees: [],
  schedules: [],
  planning: { month: '2027-02' },
  settings: null,
}

test('the default login connects to the API without suggesting demo credentials', () => {
  assert.equal(isDemo, false)
  const html = renderToStaticMarkup(
    <Login onLogin={noop} busy={false} error="" />,
  )
  assert.ok(html.includes('type="password"'))
  assert.ok(html.includes('autoComplete="username"'))
  assert.ok(html.includes('autoComplete="current-password"'))
  assert.ok(html.includes('method="post"'))
  assert.ok(html.includes('potvrď uložení hesla v prohlížeči'))
  assert.ok(!html.includes('demo123'))
  assert.ok(!html.includes('jan@smeny.demo'))
  assert.ok(!html.includes('Interaktivní ukázka'))
})

test('a pending workspace preserves signed-in identity and exposes retry/logout', () => {
  const html = renderToStaticMarkup(
    <WorkspaceConnection
      user={{ name: 'Real Manager', role: 'admin' }}
      busy={false}
      error={{ status: 501, message: 'Services pending' }}
      onRetry={noop}
      onLogout={noop}
    />,
  )
  for (const text of [
    'Real Manager',
    'Přihlášení k serveru je aktivní',
    'Přihlášení proběhlo úspěšně',
    'Načíst znovu',
    'Odhlásit se',
    'href="/logs"',
  ])
    assert.ok(html.includes(text), text)
  assert.ok(!html.includes('type="password"'))
})

test('a staff workspace error does not expose a management log shortcut', () => {
  const html = renderToStaticMarkup(
    <WorkspaceConnection
      user={{ name: 'Real Staff', role: 'staff' }}
      busy={false}
      error={{ status: 503, message: 'Server unavailable' }}
      onRetry={noop}
      onLogout={noop}
    />,
  )
  assert.ok(html.includes('Server unavailable'))
  assert.ok(!html.includes('href="/logs"'))
})

test('pending workspace loading and logout failures are visible separately', () => {
  const user = { name: 'Real Manager', role: 'admin' }
  const loading = renderToStaticMarkup(
    <WorkspaceConnection
      user={user}
      busy={true}
      onRetry={noop}
      onLogout={noop}
    />,
  )
  assert.ok(loading.includes('Načítám pracovní data'))
  assert.ok(loading.includes('disabled'))
  const failure = renderToStaticMarkup(
    <WorkspaceConnection
      user={user}
      busy={false}
      error={{ status: 501, message: 'Pending' }}
      actionError="Logout failed"
      onRetry={noop}
      onLogout={noop}
    />,
  )
  assert.ok(failure.includes('Logout failed'))
})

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
