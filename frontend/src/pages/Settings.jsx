import { useState } from 'react'
import {
  Button,
  Card,
  Check,
  Field,
  Input,
  Notice,
  PageHeader,
  SectionTitle,
  Select,
} from '../components/ui'

export function SettingsPage({ data, navigate, perform, busy }) {
  const [form, setForm] = useState(data.settings)
  const change = (key, value) => setForm((f) => ({ ...f, [key]: value }))
  const number = (key, label, min = 0, max = 168) => (
    <Field label={label} key={key}>
      <Input
        type="number"
        min={min}
        max={max}
        required
        value={form[key]}
        onChange={(e) =>
          change(key, e.target.value === '' ? '' : Number(e.target.value))
        }
      />
    </Field>
  )
  async function save(event) {
    event.preventDefault()
    await perform('saveSettings', form, 'Nastavení bylo uloženo.')
  }
  return (
    <>
      <PageHeader
        title="Nastavení"
        description="Interní pravidla plánování · pouze vedení"
      />
      <form onSubmit={save} className="max-w-5xl space-y-6">
        <div className="grid items-start gap-6 xl:grid-cols-2">
          <Card className="p-6">
            <SectionTitle>Obsazení směn</SectionTitle>
            <div className="mb-4 grid grid-cols-[1.3fr_1fr_1fr] gap-3 text-xs text-muted">
              <span>Minimální počet</span>
              <span>Denní směna</span>
              <span>Noční směna</span>
            </div>
            {[
              ['Total', 'Celkový počet'],
              ['Doctors', 'Lékaři'],
              ['Nurses', 'Sestry / bratři'],
            ].map(([key, label]) => (
              <div
                key={key}
                className="mb-3 grid grid-cols-[1.3fr_1fr_1fr] items-center gap-3"
              >
                <span className="text-sm">{label}</span>
                {['day', 'night'].map((type) => (
                  <Input
                    aria-label={`${label} · ${type === 'day' ? 'denní' : 'noční'}`}
                    key={type}
                    required
                    type="number"
                    min="0"
                    max="100"
                    value={form[`${type}${key}`]}
                    onChange={(e) =>
                      change(`${type}${key}`, Number(e.target.value))
                    }
                  />
                ))}
              </div>
            ))}
            <div className="mt-6 grid gap-5 sm:grid-cols-2">
              <Field label="Rozsah obsazení">
                <Select
                  value={form.coverage}
                  onChange={(e) => change('coverage', e.target.value)}
                >
                  <option value="weekdays">Pracovní dny</option>
                  <option value="weekends">Víkendy</option>
                </Select>
              </Field>
              {number('cutoffDays', 'Uzávěrka (dní před obdobím)', 0, 60)}
            </div>
          </Card>
          <Card className="p-6">
            <SectionTitle>Limity zaměstnanců</SectionTitle>
            <div className="grid gap-4 sm:grid-cols-2">
              {number('minDay', 'Min. denních směn', 0, 31)}
              {number('maxDay', 'Max. denních směn', form.minDay, 31)}
              {number('minNight', 'Min. nočních směn', 0, 31)}
              {number('maxNight', 'Max. nočních směn', form.minNight, 31)}
              {number('minTotal', 'Min. směn celkem', 0, 62)}
              {number('maxTotal', 'Max. směn celkem', form.minTotal, 62)}
              {number('maxHours', 'Max. pracovních hodin', 0, 744)}
              <Field label="Rozsah limitů">
                <Select
                  value={form.limitScope}
                  onChange={(e) => change('limitScope', e.target.value)}
                >
                  <option value="week">Za týden</option>
                  <option value="period">Za celé období</option>
                </Select>
              </Field>
            </div>
          </Card>
          <Card className="p-6">
            <SectionTitle>Odpočinek a pravidla</SectionTitle>
            <div className="space-y-2">
              <Check
                label="Minimální odpočinek aktivní"
                checked={form.restEnabled}
                onChange={(v) => change('restEnabled', v)}
              />
              <Check
                label="Zákaz denní po noční"
                checked={form.noDayAfterNight}
                onChange={(v) => change('noDayAfterNight', v)}
              />
              <Check
                label="Zákaz více směn v jednom dni"
                checked={form.noDouble}
                onChange={(v) => change('noDouble', v)}
              />
            </div>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              {form.restEnabled &&
                number('restHours', 'Min. odpočinek (hodin)', 12, 72)}
              {number(
                'maxConsecutiveDays',
                'Max. pracovních dnů za sebou',
                1,
                31,
              )}
              {number(
                'maxConsecutiveNights',
                'Max. nočních směn za sebou',
                1,
                31,
              )}
            </div>
          </Card>
          <Card className="p-6">
            <SectionTitle>Kvalifikace a výjimky</SectionTitle>
            <Field label="Konkrétní kvalifikace">
              <Select
                value={form.qualification}
                onChange={(e) => change('qualification', e.target.value)}
              >
                {[
                  ...new Set(data.employees.flatMap((p) => p.qualifications)),
                ].map((q) => (
                  <option key={q}>{q}</option>
                ))}
              </Select>
            </Field>
            <div className="mt-5 grid gap-5 sm:grid-cols-2">
              {number('qualificationDay', 'Min. na denní', 0, 100)}
              {number('qualificationNight', 'Min. na noční', 0, 100)}
            </div>
            <p className="mt-5 text-sm leading-relaxed text-muted">
              Individuální limity a pravidla spolupráce nastavíš v účtu
              zaměstnance.
            </p>
            <Button
              className="mt-4"
              variant="secondary"
              onClick={() => navigate('employees')}
            >
              Správa zaměstnanců
            </Button>
          </Card>
        </div>
        <Notice>
          Globální pravidla platí pro všechny, pokud vedení nezadá individuální
          výjimku. Denní i noční směna má 12 hodin.
        </Notice>
        <div className="flex justify-end">
          <Button type="submit" disabled={busy} icon="check">
            {busy ? 'Ukládání…' : 'Uložit nastavení'}
          </Button>
        </div>
      </form>
    </>
  )
}
