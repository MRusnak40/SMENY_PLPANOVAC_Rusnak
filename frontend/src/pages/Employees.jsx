import { useState } from 'react'
import { isDemo } from '../services/api'
import {
  CooperationEditor,
  LimitRulesEditor,
} from '../components/PlanningRules'
import {
  Avatar,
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
  Table,
} from '../components/ui'
// seznam filtruji jen pro zobrazeni; ulozena data meni az formular pres API.
export function EmployeesPage({ data, navigate }) {
  const [search, setSearch] = useState('')
  const [profession, setProfession] = useState('all')
  const employees = data.employees.filter(
    (p) =>
      p.name
        .toLocaleLowerCase('cs')
        .includes(search.toLocaleLowerCase('cs')) &&
      (profession === 'all' || p.professionType === profession),
  )
  return (
    <>
      <PageHeader title="Zaměstnanci" description="Správa účtů a personálu">
        <Button
          icon="plus"
          onClick={() => navigate('employee', { id: 'new' })}
        >
          Přidat zaměstnance
        </Button>
      </PageHeader>
      <div className="mb-6 grid max-w-2xl gap-4 sm:grid-cols-[1.4fr_1fr]">
        <Field label="Vyhledávání">
          <span className="relative">
            <span className="pointer-events-none absolute top-3 left-3 text-muted">
              <Icon name="search" className="size-4" />
            </span>
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Zadej jméno"
              className="min-h-11 w-full rounded-lg border border-line py-2.5 pr-3 pl-10 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/15"
            />
          </span>
        </Field>
        <Field label="Profese">
          <Select
            value={profession}
            onChange={(e) => setProfession(e.target.value)}
          >
            <option value="all">Všechny profese</option>
            <option value="doctor">Lékaři</option>
            <option value="nurse">Sestry a bratři</option>
          </Select>
        </Field>
      </div>
      {employees.length ? (
        <Table
          headings={[
            'Zaměstnanec',
            'Profese',
            'Kvalifikace',
            'Přístup',
            'Akce',
          ]}
        >
          {employees.map((person) => (
            <tr key={person.id}>
              <td>
                <span className="flex items-center gap-3">
                  <Avatar name={person.name} />
                  <span className="font-medium">{person.name}</span>
                </span>
              </td>
              <td>{person.profession}</td>
              <td>
                <span className="block max-w-52 text-xs leading-relaxed text-muted">
                  {person.qualifications.join(', ') || 'Bez kvalifikace'}
                </span>
              </td>
              <td>
                <Badge tone={person.active ? 'green' : 'gray'}>
                  {person.active ? 'Aktivní' : 'Neaktivní'}
                </Badge>
              </td>
              <td>
                <Button
                  variant="ghost"
                  onClick={() => navigate('employee', { id: person.id })}
                  className="px-0"
                >
                  Otevřít účet
                  <Icon name="arrow" className="size-4" />
                </Button>
              </td>
            </tr>
          ))}
        </Table>
      ) : (
        <Card>
          <Empty
            title="Žádný zaměstnanec nenalezen"
            description="Zkus jiné jméno nebo změň filtr profese."
          />
        </Card>
      )}
    </>
  )
}



// ****************************************************************************
// *** povinne [p02] | sprava personalu ***
// - createEmployee a updateEmployee smeruji do backend/services/employees.py.
// - neaktivni ucet plni moznost deaktivace; kvalifikace a pravidla uklada replace_employee_relations.
// ****************************************************************************
// formular naplnim existujicim zamestnancem, nebo pripravim prazdne udaje noveho uctu.
export function EmployeeForm({ data, id, navigate, perform, busy }) {
  const original = data.employees.find((p) => p.id === id)
  const [form, setForm] = useState(
    original
      ? {
          ...original,
          qualificationText: original.qualifications.join(', '),
          password: '',
        }
      : {
          name: '',
          email: '',
          password: '',
          professionType: 'doctor',
          profession: 'Lékař',
          qualificationText: '',
          active: true,
          blockedIds: [],
          requiredIds: [],
          maxHours: 60,
          minShifts: 0,
          maxShifts: 5,
        },
  )
  const change = (key, value) => setForm((f) => ({ ...f, [key]: value }))
  if (id !== 'new' && !original)
    return (
      <Empty
        title="Zaměstnanec nenalezen"
        action={
          <Button onClick={() => navigate('employees')}>
            Zpět na zaměstnance
          </Button>
        }
      />
    )
  async function submit(event) { // ulozeni predavam pres perform; po uspechu se obnovi workspace a vratim se do seznamu.
    event.preventDefault()
    const { qualificationText, ...values } = form
    const result = await perform(
      'saveEmployee',
      {
        ...values,
        qualifications: qualificationText
          .split(',')
          .map((v) => v.trim())
          .filter(Boolean),
      },
      original
        ? 'Změny zaměstnance byly uloženy.'
        : isDemo
          ? 'Ukázkový účet byl vytvořen.'
          : 'Účet byl vytvořen.',
    )
    if (result) navigate('employees')
  }
  return (
    <>
      <PageHeader
        title={original ? 'Správa zaměstnance' : 'Nový zaměstnanec'}
        description={
          original
            ? `Pouze vedení · ${original.name}`
            : 'Vytvoření nového účtu a přístupu'
        }
      />
      <form onSubmit={submit} className="max-w-4xl space-y-6">
        {original && (
          <div className="mb-8 flex items-center gap-4">
            <Avatar name={original.name} large />
            <div>
              <h2 className="text-xl font-semibold">{original.name}</h2>
              <p className="mt-1 text-sm text-muted">
                {original.profession} ·{' '}
                {original.active ? 'Aktivní účet' : 'Neaktivní účet'}
              </p>
            </div>
          </div>
        )}
        <Card className="p-6">
          <SectionTitle>Osobní a přihlašovací údaje</SectionTitle>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Jméno a příjmení">
              <Input
                required
                maxLength={150}
                value={form.name}
                onChange={(e) => change('name', e.target.value)}
                autoComplete="name"
                placeholder="Jméno a příjmení"
              />
            </Field>
            <Field label="Přihlašovací e-mail">
              <Input
                type="email"
                required
                value={form.email}
                onChange={(e) => change('email', e.target.value)}
                autoComplete="off"
                placeholder="jmeno@nemocnice.cz"
              />
            </Field>
            <Field
              label={original ? 'Nové heslo (nepovinné)' : 'Počáteční heslo'}
              hint={
                original
                  ? 'Prázdné pole ponechá stávající heslo.'
                  : 'Zaměstnanec se přihlásí tímto e-mailem a heslem.'
              }
            >
              <Input
                type="password"
                required={!original}
                minLength={8}
                value={form.password}
                onChange={(e) => change('password', e.target.value)}
                autoComplete="new-password"
              />
            </Field>
            <div className="pt-6">
              <Check
                label="Účet je aktivní"
                checked={form.active}
                onChange={(value) => change('active', value)}
              />
            </div>
          </div>
        </Card>
        <Card className="p-6">
          <SectionTitle>Profesní údaje</SectionTitle>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Profese">
              <Select
                value={form.professionType}
                onChange={(e) => {
                  change('professionType', e.target.value)
                  change(
                    'profession',
                    e.target.value === 'doctor'
                      ? 'Lékař / lékařka'
                      : 'Zdravotní sestra / bratr',
                  )
                }}
              >
                <option value="doctor">Lékař / lékařka</option>
                <option value="nurse">Zdravotní sestra / bratr</option>
              </Select>
            </Field>
            <Field label="Kvalifikace" hint="Více kvalifikací odděl čárkou.">
              <Input
                value={form.qualificationText}
                onChange={(e) => change('qualificationText', e.target.value)}
                placeholder="Interní lékařství, urgentní medicína"
              />
            </Field>
          </div>
        </Card>
        <Card className="p-6">
          <SectionTitle>Interní individuální nastavení</SectionTitle>
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              ['minShifts', 'Min. směn za týden'],
              ['maxShifts', 'Max. směn za týden'],
              ['maxHours', 'Max. hodin za týden'],
            ].map(([key, label]) => (
              <Field label={label} key={key}>
                <Input
                  type="number"
                  min="0"
                  max={key === 'maxHours' ? 168 : 7}
                  value={form[key] ?? ''}
                  placeholder="Výchozí pravidlo"
                  onChange={(e) =>
                    change(
                      key,
                      e.target.value === '' ? null : Number(e.target.value),
                    )
                  }
                />
              </Field>
            ))}
          </div>
          <div className="mt-6 grid gap-6 sm:grid-cols-2">
            {[
              ['blockedIds', 'Nesmí pracovat s'],
              ['requiredIds', 'Povinná spolupráce s alespoň jedním'],
            ].map(([key, label]) => (
              <div key={key}>
                <p className="mb-2 text-sm font-medium">{label}</p>
                <div className="max-h-44 overflow-y-auto rounded-lg border border-line p-3">
                  {data.employees
                    .filter((p) => p.id !== id)
                    .map((p) => (
                      <Check
                        key={p.id}
                        label={p.name}
                        checked={(form[key] || []).includes(p.id)}
                        onChange={(checked) =>
                          change(
                            key,
                            checked
                              ? [...(form[key] || []), p.id]
                              : form[key].filter((v) => v !== p.id),
                          )
                        }
                      />
                    ))}
                </div>
              </div>
            ))}
          </div>
          <div className="mt-5">
            <Notice>
              Prázdné individuální limity přebírají globální nastavení.
              Personál tato pravidla nevidí.
            </Notice>
          </div>
        </Card>
        <Card className="space-y-6 p-6">
          <SectionTitle>Týdenní, celkové a časové výjimky</SectionTitle>
          <LimitRulesEditor
            value={form.limitRules || []}
            onChange={(v) => change('limitRules', v)}
          />
          <SectionTitle>Časová pravidla spolupráce</SectionTitle>
          <CooperationEditor
            value={form.cooperationRules || []}
            onChange={(v) => change('cooperationRules', v)}
            employees={data.employees.filter((p) => p.id !== id)}
          />
        </Card>
        <div className="flex justify-between gap-4">
          <Button variant="secondary" onClick={() => navigate('employees')}>
            Zpět
          </Button>
          <Button type="submit" disabled={busy} icon="check">
            {busy ? 'Ukládání…' : original ? 'Uložit změny' : 'Vytvořit účet'}
          </Button>
        </div>
      </form>
    </>
  )
}
