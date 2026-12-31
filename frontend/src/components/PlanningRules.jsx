import { Button, Check, Field, Input, Select } from './ui'
import { weekdays } from '../lib/dates'

function Dates({ rule, change }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {['from', 'to'].map((key) => (
        <Field
          key={key}
          label={
            key === 'from' ? 'Platí od (nepovinné)' : 'Platí do (nepovinné)'
          }
        >
          <Input
            type="date"
            value={rule[key] || ''}
            required={Boolean(rule.from || rule.to)}
            min={key === 'to' ? rule.from || undefined : undefined}
            onChange={(e) => change(key, e.target.value || null)}
          />
        </Field>
      ))}
    </div>
  )
}

export function LimitRulesEditor({ value, onChange, individual = true }) {
  const update = (index, key, v) =>
    onChange(value.map((r, i) => (i === index ? { ...r, [key]: v } : r)))
  return (
    <div className="space-y-5">
      <p className="text-sm text-muted">
        Týdenní a celkové limity mohou platit současně.{' '}
        {individual
          ? 'Prázdná pole přebírají globální pravidla.'
          : 'Pokud přidáš pravidla, nahradí základní limity. Prázdné pole dané omezení nezapíná.'}
      </p>
      {value.map((rule, index) => {
        const change = (key, v) => update(index, key, v)
        return (
          <fieldset
            key={index}
            className="space-y-4 rounded-lg border border-line p-4"
          >
            <legend className="px-2 text-sm font-medium">
              Pravidlo {index + 1}
            </legend>
            <Field label="Rozsah">
              <Select
                value={rule.scope}
                onChange={(e) => change('scope', e.target.value)}
              >
                <option value="week">Za týden</option>
                <option value="period">Za celé období</option>
              </Select>
            </Field>
            <Dates rule={rule} change={change} />
            <div className="grid gap-3 sm:grid-cols-3">
              {[
                ['minDay', 'Min. denních'],
                ['maxDay', 'Max. denních'],
                ['minNight', 'Min. nočních'],
                ['maxNight', 'Max. nočních'],
                ['minTotal', 'Min. celkem'],
                ['maxTotal', 'Max. celkem'],
                ['maxHours', 'Max. hodin'],
                ['maxConsecutiveDays', 'Max. dnů za sebou'],
                ['maxConsecutiveNights', 'Max. nocí za sebou'],
                ['restHours', 'Odpočinek (hodin)'],
              ].map(([key, label]) => (
                <Field key={key} label={label}>
                  <Input
                    type="number"
                    min={key.startsWith('maxConsecutive') ? 1 : 0}
                    max={
                      key === 'restHours'
                        ? 72
                        : key === 'maxHours'
                          ? rule.scope === 'week'
                            ? 168
                            : 8784
                          : key.startsWith('maxConsecutive')
                            ? 366
                            : rule.scope === 'week'
                              ? key.endsWith('Total')
                                ? 14
                                : 7
                              : key.endsWith('Total')
                                ? 732
                                : 366
                    }
                    step={key.endsWith('Hours') ? '0.5' : '1'}
                    value={rule[key] ?? ''}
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
            <div className="grid gap-3 sm:grid-cols-3">
              {[
                ['restEnabled', 'Minimální odpočinek'],
                ['noDouble', 'Zákaz dvojité směny'],
                ['noDayAfterNight', 'Zákaz denní po noční'],
              ].map(([key, label]) => (
                <Field key={key} label={label}>
                  <Select
                    value={rule[key] == null ? '' : String(rule[key])}
                    onChange={(e) =>
                      change(
                        key,
                        e.target.value === ''
                          ? null
                          : e.target.value === 'true',
                      )
                    }
                  >
                    <option value="">Základní nastavení</option>
                    <option value="true">Zapnuto</option>
                    <option value="false">Vypnuto</option>
                  </Select>
                </Field>
              ))}
            </div>
            <Button
              variant="ghost"
              onClick={() => onChange(value.filter((_, i) => i !== index))}
            >
              Odebrat pravidlo
            </Button>
          </fieldset>
        )
      })}
      <Button
        variant="secondary"
        onClick={() => onChange([...value, { scope: 'week' }])}
      >
        Přidat limit nebo časovou výjimku
      </Button>
    </div>
  )
}

export function CooperationEditor({ value, onChange, employees }) {
  const update = (index, key, v) =>
    onChange(value.map((r, i) => (i === index ? { ...r, [key]: v } : r)))
  return (
    <div className="space-y-5">
      {value.map((rule, index) => {
        const change = (key, v) => update(index, key, v)
        return (
          <fieldset
            key={index}
            className="space-y-4 rounded-lg border border-line p-4"
          >
            <legend className="px-2 text-sm font-medium">
              Spolupráce {index + 1}
            </legend>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Pravidlo">
                <Select
                  value={rule.relationType}
                  onChange={(e) => change('relationType', e.target.value)}
                >
                  <option value="blocked">Zakázaná spolupráce</option>
                  <option value="required">
                    Alespoň jeden z vybraných kolegů
                  </option>
                </Select>
              </Field>
              <Field label="Směny">
                <Select
                  value={rule.shiftType}
                  onChange={(e) => change('shiftType', e.target.value)}
                >
                  <option value="both">Denní i noční</option>
                  <option value="day">Denní</option>
                  <option value="night">Noční</option>
                </Select>
              </Field>
            </div>
            <Check
              label="Pravidlo aktivní (vypnutí dočasně pozastaví odpovídající pravidlo)"
              checked={rule.enabled}
              onChange={(v) => change('enabled', v)}
            />
            <Dates rule={rule} change={change} />
            <div className="flex flex-wrap gap-3">
              {weekdays.map((day, i) => (
                <Check
                  key={day}
                  label={day}
                  checked={rule.weekdays.includes(i)}
                  onChange={(checked) =>
                    change(
                      'weekdays',
                      checked
                        ? [...rule.weekdays, i]
                        : rule.weekdays.filter((d) => d !== i),
                    )
                  }
                />
              ))}
            </div>
            <div className="max-h-44 overflow-y-auto">
              {employees.map((p) => (
                <Check
                  key={p.id}
                  label={p.name}
                  checked={rule.colleagueIds.includes(p.id)}
                  onChange={(checked) =>
                    change(
                      'colleagueIds',
                      checked
                        ? [...rule.colleagueIds, p.id]
                        : rule.colleagueIds.filter((id) => id !== p.id),
                    )
                  }
                />
              ))}
            </div>
            <Button
              variant="ghost"
              onClick={() => onChange(value.filter((_, i) => i !== index))}
            >
              Odebrat spolupráci
            </Button>
          </fieldset>
        )
      })}
      <Button
        variant="secondary"
        onClick={() =>
          onChange([
            ...value,
            {
              relationType: 'blocked',
              enabled: true,
              shiftType: 'both',
              colleagueIds: [],
              weekdays: [0, 1, 2, 3, 4, 5, 6],
            },
          ])
        }
      >
        Přidat časové pravidlo spolupráce
      </Button>
    </div>
  )
}
