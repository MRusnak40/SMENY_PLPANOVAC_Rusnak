import { useState } from 'react'
import { LimitRulesEditor } from '../components/PlanningRules'
import { defaultSettings, staffingProfiles } from '../lib/planning'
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



// ****************************************************************************
// *** povinne [p04] | formular pravidel ***
// - saveSettings preda overena pole backend/services/settings.py -> save_settings.
// - po uspechu se nacte ulozena konfigurace; nove rozepsane zmeny se zachovaji.
// ****************************************************************************
// form je mistni koncept; do databaze se pravidla dostanou az po Ulozit nastaveni.
export function SettingsPage({ data, navigate, perform, busy }) {
  const [form, setForm] = useState(data.settings || defaultSettings)
  const unsaved =
    JSON.stringify(form) !== JSON.stringify(data.settings || defaultSettings)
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
  async function save(event) { // prevezmu potvrzene hodnoty serveru, ale neprepisu nove upravy zadane behem cekani.
    event.preventDefault()
    // zachova upravy zadane behem ukladani.
    const submitted = form
    const saved = await perform(
      'saveSettings',
      submitted,
      'Nastavení bylo uloženo.',
    )
    if (saved?.workspace?.settings)
      setForm((current) =>
        current === submitted ? saved.workspace.settings : current,
      )
  }
  return (
    <>
      <PageHeader
        title="Nastavení"
        description="Interní pravidla plánování · pouze vedení"
      />
      <form onSubmit={save} className="max-w-5xl space-y-6">
        {!data.settings && (
          <Notice>
            Nastavení ještě není uložené. Vyplň a ulož výchozí pravidla.
          </Notice>
        )}
        {data.settings && unsaved && (
          <Notice>Změny ještě nejsou uložené.</Notice>
        )}
        <div className="grid items-start gap-6 xl:grid-cols-2">
          <Card className="p-6">
            <SectionTitle>Základní obsazení směn</SectionTitle>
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
              <p className="text-sm text-muted">
                Platí pro všechny dny. Samostatné profily níže mají přednost.
              </p>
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
                value={form.qualification || ''}
                onChange={(e) => change('qualification', e.target.value)}
              >
                <option value="">Bez kvalifikačního minima</option>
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
        <Card className="space-y-5 p-6">
          <SectionTitle>
            Samostatné obsazení pracovních dnů a víkendů
          </SectionTitle>
          <p className="text-sm text-muted">
            Bez samostatných profilů platí základní obsazení pro všechny dny.
          </p>
          {(form.coverageProfiles || []).map((profile, index) => {
            const update = (key, value) =>
              change(
                'coverageProfiles',
                form.coverageProfiles.map((p, i) =>
                  i === index ? { ...p, [key]: value } : p,
                ),
              )
            return (
              <fieldset
                key={`${profile.dayKind}-${profile.shiftType}`}
                className="rounded-lg border border-line p-4"
              >
                <legend className="px-2 text-sm font-medium">
                  {profile.dayKind === 'weekdays'
                    ? 'Pracovní dny'
                    : 'Víkendy'}{' '}
                  · {profile.shiftType === 'day' ? 'denní' : 'noční'}
                </legend>
                <div className="grid gap-3 sm:grid-cols-3">
                  {[
                    ['total', 'Celkem'],
                    ['doctors', 'Min. lékařů'],
                    ['nurses', 'Min. sester'],
                    ['qualificationCount', 'Min. kvalifikovaných lékařů'],
                  ].map(([key, label]) => (
                    <Field key={key} label={label}>
                      <Input
                        type="number"
                        required
                        min="0"
                        max="100"
                        value={profile[key]}
                        onChange={(e) => update(key, Number(e.target.value))}
                      />
                    </Field>
                  ))}
                  <Field label="Kvalifikace">
                    <Select
                      value={profile.qualification || ''}
                      onChange={(e) =>
                        update('qualification', e.target.value || null)
                      }
                    >
                      <option value="">Bez kvalifikačního minima</option>
                      {[
                        ...new Set(
                          data.employees.flatMap((p) => p.qualifications),
                        ),
                      ].map((q) => (
                        <option key={q}>{q}</option>
                      ))}
                    </Select>
                  </Field>
                </div>
              </fieldset>
            )
          })}
          <Button
            variant="secondary"
            onClick={() =>
              change(
                'coverageProfiles',
                form.coverageProfiles?.length ? [] : staffingProfiles(form),
              )
            }
          >
            {form.coverageProfiles?.length
              ? 'Použít základní obsazení'
              : 'Nastavit samostatné profily'}
          </Button>
        </Card>
        <Card className="p-6">
          <SectionTitle>
            Souběžné týdenní a celkové limity, časové výjimky
          </SectionTitle>
          <LimitRulesEditor
            value={form.limitRules || []}
            onChange={(v) => change('limitRules', v)}
            individual={false}
          />
        </Card>
        <Notice>
          Globální pravidla platí pro všechny, pokud vedení nezadá
          individuální výjimku. Denní i noční směna má 12 hodin.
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
