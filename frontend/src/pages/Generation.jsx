import { useEffect, useState } from 'react'
import { monthLabel } from '../lib/dates'
import { isDemo } from '../services/api'
import {
  Badge,
  Button,
  Card,
  Field,
  Icon,
  Input,
  Notice,
  PageHeader,
  SectionTitle,
  Select,
  Table,
} from '../components/ui'



// ****************************************************************************
// *** povinne [p06, p07] | ovladani vypoctu ***
// - start posle volby pres perform -> http-api.startGeneration -> backend/routers/generation.py.
// - pozastaveni a obnoveni vola controlGeneration; restart nejprve zastavi a otevre konfiguraci.
// - skutecny vypocet bezi v backend/services/processes.py -> worker -> rules.search_batch.
// ****************************************************************************
// zde pouze ovladam backend a zobrazuji jeho stav; narocne hledani nebezi v prohlizeci.
export function GenerationPage({ data, navigate, perform, refresh, busy }) {
  const [config, setConfig] = useState({
    month: data.planning.month,
    processSelection: data.job?.processSelection === 'manual' ? 'manual' : 'auto',
    // obnovi nastaveni posledniho ulozeneho vypoctu.
    processes: data.job?.processes ?? 4,
    mode: data.job?.mode ?? 'LIMIT',
    limit: data.job?.target ?? 3,
    timeout: data.job?.timeout ?? 10,
    from: data.planning.from || '',
    to: data.planning.to || '',
  })
  const [tab, setTab] = useState(data.job ? 'run' : 'setup')
  const [selected, setSelected] = useState('')
  const job = data.job
  useEffect(() => { // za behu nacitam stav kazdou sekundu; pri opusteni stranky zrusim interval.
    if (job?.status !== 'running') return
    const timer = setInterval(() => {
      // chybu obnoveni zobrazi aplikace; opakovane nacitani pocka na dalsi otevreni stranky.
      refresh().catch(() => clearInterval(timer))
    }, 1000)
    return () => clearInterval(timer)
  }, [job?.status, refresh])
  const results = data.schedules.filter(
    (s) => s.month === (job?.month || config.month) && s.status === 'draft',
  )
  const selectedId = results.some((s) => s.id === selected)
    ? selected
    : results[0]?.id
  const active = ['running', 'paused'].includes(job?.status)
  const change = (key, value) => setConfig((c) => ({ ...c, [key]: value }))
  async function start(event) { // automatickou kapacitu posilam jako null; vhodny pocet procesu urci backend podle CPU a RAM.
    event.preventDefault()
    const { processSelection, ...parameters } = config
    if (
      await perform(
        'startGeneration',
        {
          ...parameters,
          processes: processSelection === 'auto' ? null : parameters.processes,
          from: config.from || null,
          to: config.to || null,
        },
        isDemo ? 'Ukázka generování spuštěna.' : 'Výpočet spuštěn.',
      )
    )
      setTab('run')
  }
  return (
    <>
      <PageHeader
        title={
          tab === 'results'
            ? 'Výsledky generování'
            : tab === 'run'
              ? 'Průběh generování'
              : 'Generování'
        }
        description={
          tab === 'setup'
            ? 'Příprava a spuštění výpočtu rozpisu'
            : `${monthLabel(job?.month || config.month)} · ${job?.mode || config.mode}`
        }
      >
        <Button
          variant="secondary"
          icon="settings"
          onClick={() => navigate('settings')}
        >
          Nastavení
        </Button>
      </PageHeader>
      {isDemo && (
        <div className="mb-6">
          <Notice>
            Ukázka používá předem připravené rozpisy. Automatickou volbu
            výkonu a skutečné rozdělování práce provádí pouze backend.
          </Notice>
        </div>
      )}
      <div className="mb-6 flex flex-wrap gap-2">
        {[
          ['setup', 'Konfigurace'],
          ['run', 'Průběh'],
          ['results', `Výsledky (${results.length})`],
        ].map(([key, label]) => (
          <Button
            key={key}
            variant={tab === key ? 'primary' : 'secondary'}
            disabled={key === 'run' && !job}
            onClick={() => setTab(key)}
          >
            {label}
          </Button>
        ))}
      </div>
      {tab === 'setup' && (
        <form onSubmit={start} className="max-w-3xl space-y-6">
          <Card className="p-6">
            <SectionTitle>Parametry výpočtu</SectionTitle>
            <div className="grid gap-5 sm:grid-cols-2">
              <Field label="Plánovaný měsíc">
                <Input
                  type="month"
                  required
                  value={config.month}
                  onChange={(e) =>
                    setConfig((c) => ({
                      ...c,
                      month: e.target.value,
                      from: '',
                      to: '',
                    }))
                  }
                />
              </Field>
              <div className="space-y-3">
                <Field
                  label="Počet procesů"
                  hint="Nepotřebné procesy čekají. Práce se přerozděluje podle zbývajících možností a požadovaných výsledků."
                >
                  <Select
                    value={config.processSelection}
                    onChange={(e) => change('processSelection', e.target.value)}
                  >
                    <option value="auto">Automaticky podle CPU a paměti</option>
                    <option value="manual">Vlastní maximum procesů</option>
                  </Select>
                </Field>
                {config.processSelection === 'manual' && (
                  <Field label="Maximální počet procesů">
                    <Input
                      required
                      type="number"
                      min="1"
                      max="32"
                      value={config.processes}
                      onChange={(e) => change('processes', Number(e.target.value))}
                    />
                  </Field>
                )}
              </div>
            </div>
            <div className="mt-5 grid gap-5 sm:grid-cols-2">
              <Field label="Vlastní období od (nepovinné)">
                <Input
                  type="date"
                  value={config.from}
                  required={Boolean(config.from || config.to)}
                  min={`${config.month}-01`}
                  onChange={(e) => change('from', e.target.value)}
                />
              </Field>
              <Field label="Vlastní období do (nepovinné)">
                <Input
                  type="date"
                  value={config.to}
                  required={Boolean(config.from || config.to)}
                  min={config.from || `${config.month}-01`}
                  onChange={(e) => change('to', e.target.value)}
                />
              </Field>
            </div>
            <Button
              className="mt-5"
              variant="secondary"
              disabled={busy || active}
              onClick={() =>
                perform(
                  'selectPlanningPeriod',
                  {
                    month: config.month,
                    from: config.from || null,
                    to: config.to || null,
                  },
                  'Plánované období a uzávěrka byly uloženy.',
                )
              }
            >
              Nastavit období pro požadavky personálu
            </Button>
            <fieldset className="mt-7">
              <legend className="mb-3 text-sm font-medium">
                Režim výpočtu
              </legend>
              <div className="grid gap-3 sm:grid-cols-3">
                {[
                  ['UNLIMITED', 'Všechny platné rozpisy'],
                  ['LIMIT', 'Zvolený počet řešení'],
                  ['TIMEOUT', 'Hledání po zadanou dobu'],
                ].map(([mode, label]) => (
                  <label
                    key={mode}
                    className={`cursor-pointer rounded-lg border p-4 motion-safe:transition-colors ${config.mode === mode ? 'border-brand bg-brand-soft/60' : 'border-line hover:border-brand/40'}`}
                  >
                    <span className="flex items-center justify-between gap-3 text-sm font-semibold text-ink">
                      {mode === 'LIMIT'
                        ? 'LIMIT N'
                        : mode === 'TIMEOUT'
                          ? 'TIMEOUT X'
                          : mode}
                      <input
                        type="radio"
                        name="mode"
                        value={mode}
                        checked={config.mode === mode}
                        onChange={() => change('mode', mode)}
                        className="size-4 accent-brand"
                      />
                    </span>
                    <span className="mt-2 block text-xs text-muted">
                      {label}
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
            {config.mode !== 'UNLIMITED' && (
              <div className="mt-6 max-w-xs">
                <Field
                  label={
                    config.mode === 'LIMIT'
                      ? 'Počet výsledků'
                      : 'Časový limit (sekundy)'
                  }
                >
                  <Input
                    required
                    type="number"
                    min="1"
                    max={config.mode === 'LIMIT' ? 100 : 3600}
                    value={
                      config.mode === 'LIMIT' ? config.limit : config.timeout
                    }
                    onChange={(e) =>
                      change(
                        config.mode === 'LIMIT' ? 'limit' : 'timeout',
                        Number(e.target.value),
                      )
                    }
                  />
                </Field>
              </div>
            )}
          </Card>
          <p className="text-sm text-muted">
            Před výpočtem se ověří vstupní data. Změny konfigurace se použijí
            až při novém spuštění.
          </p>
          {active && (
            <Notice tone="amber">
              Nejdřív zastav aktuální běh v záložce Průběh.
            </Notice>
          )}
          <Button type="submit" icon="play" disabled={busy || active}>
            Spustit {isDemo ? 'ukázku výpočtu' : 'výpočet'}
          </Button>
        </form>
      )}
      {tab === 'run' && job && (
        <div className="max-w-4xl space-y-6">
          {job.stale && (
            <Notice tone="amber">
              Požadavky nebo pravidla se změnily. Běh používá původní
              konfiguraci; nové změny použije restart.
            </Notice>
          )}
          <Card className="p-6">
            <SectionTitle
              aside={
                <Badge
                  tone={
                    job.status === 'running'
                      ? 'blue'
                      : job.status === 'paused'
                        ? 'amber'
                        : job.status === 'failed'
                          ? 'red'
                          : job.status === 'stopped'
                            ? 'gray'
                            : 'green'
                  }
                >
                  {job.status === 'running'
                    ? 'Probíhá výpočet'
                    : job.status === 'paused'
                      ? 'Pozastaveno'
                      : job.status === 'stopped'
                        ? 'Zastaveno'
                        : job.status === 'failed'
                          ? 'Chyba výpočtu'
                          : 'Dokončeno'}
                </Badge>
              }
            >
              Nalezené rozpisy
            </SectionTitle>
            <p className="my-5 text-4xl font-semibold tracking-tight tabular-nums">
              {job.found}
              <span className="ml-2 text-xl font-normal text-muted">
                / {job.target ?? '∞'}
              </span>
            </p>
            {job.target != null && (
              <progress
                aria-label="Nalezené rozpisy"
                value={job.found}
                max={job.target || 1}
                className="h-2 w-full overflow-hidden rounded-full accent-brand [&::-webkit-progress-bar]:bg-brand-soft [&::-webkit-progress-value]:bg-brand [&::-moz-progress-bar]:bg-brand"
              />
            )}
            {job.reason && (
              <p className="mt-4 text-sm text-muted">{job.reason}</p>
            )}
          </Card>
          <div>
            <SectionTitle>Stav pracovních procesů</SectionTitle>
            <p className="mb-4 text-sm text-muted">
              Aktivně hledá {job.activeProcesses ?? 0} z nejvýše {job.processes}
              {' '}procesů{job.processSelection === 'auto' ? ' · automatická volba' : ''}.
            </p>
            <Table
              headings={['Proces', 'Stav', 'Nalezeno']}
              minWidth="min-w-[320px]"
            >
              {(job.workers || []).map((worker) => (
                <tr key={worker.id}>
                  <td>
                    <span className="flex items-center gap-3">
                      <Icon
                        name="cpu"
                        className={`size-4 text-brand ${worker.status === 'running' ? 'motion-safe:animate-pulse' : ''}`}
                      />
                      Proces {worker.id}
                    </span>
                  </td>
                  <td>
                    <span className="flex items-center gap-2">
                      <span
                        className={`size-1.5 rounded-full ${worker.status === 'running' ? 'bg-brand' : 'bg-muted/50'}`}
                      />
                      {{
                        running: 'Pracuje',
                        queued: 'Čeká na práci',
                        paused: 'Pozastaven',
                        completed: 'Dokončen',
                        stopped: 'Ukončen',
                        failed: 'Chyba',
                      }[worker.status] || worker.status}
                    </span>
                  </td>
                  <td className="tabular-nums">{worker.found}</td>
                </tr>
              ))}
            </Table>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button
              icon={job.status === 'paused' ? 'play' : 'pause'}
              variant="secondary"
              disabled={busy || !active}
              onClick={() =>
                perform(
                  'controlGeneration',
                  { action: job.status === 'paused' ? 'resume' : 'pause' },
                  job.status === 'paused'
                    ? 'Výpočet pokračuje.'
                    : 'Výpočet pozastaven.',
                )
              }
            >
              {job.status === 'paused' ? 'Pokračovat' : 'Pozastavit'}
            </Button>
            <Button
              variant="secondary"
              icon="restart"
              disabled={busy}
              onClick={async () => {
                if (
                  active &&
                  !(await perform('controlGeneration', { action: 'stop' }))
                )
                  return
                setTab('setup')
              }}
            >
              Změnit a restartovat
            </Button>
            <Button
              variant="danger"
              disabled={busy || !active}
              onClick={() =>
                perform(
                  'controlGeneration',
                  { action: 'stop' },
                  'Výpočet zastaven.',
                )
              }
            >
              Zastavit
            </Button>
            <Button
              disabled={!results.length}
              onClick={() => setTab('results')}
            >
              Zobrazit výsledky
            </Button>
          </div>
        </div>
      )}
      {tab === 'results' && (
        <div className="max-w-4xl space-y-6">
          {results.length ? (
            <>
              <Table
                headings={['Návrh', 'Stav', 'Akce']}
                minWidth="min-w-[360px]"
              >
                {results.map((s) => (
                  <tr key={s.id}>
                    <td>
                      <label className="flex cursor-pointer items-center gap-3 font-medium">
                        <input
                          type="radio"
                          name="schedule"
                          className="accent-brand"
                          checked={selectedId === s.id}
                          onChange={() => setSelected(s.id)}
                        />
                        {s.name}
                      </label>
                    </td>
                    <td>
                      <Badge tone="blue">
                        {isDemo ? 'Ukázkový návrh' : 'Návrh'}
                      </Badge>
                    </td>
                    <td>
                      <Button
                        variant="ghost"
                        onClick={() =>
                          navigate('schedules', { scheduleId: s.id })
                        }
                      >
                        Zobrazit
                        <Icon name="arrow" className="size-4" />
                      </Button>
                    </td>
                  </tr>
                ))}
              </Table>
              <Card className="space-y-5 p-6">
                <SectionTitle>
                  Vybraný návrh ·{' '}
                  {results.find((s) => s.id === selectedId)?.name}
                </SectionTitle>
                <Notice>
                  {isDemo
                    ? 'Zveřejnění mění pouze ukázková data. Kontrolu všech závazných pravidel musí provést budoucí backend.'
                    : 'Před zveřejněním server ověří obsazení a všechna pravidla.'}
                </Notice>
                <div className="flex flex-wrap gap-3">
                  <Button
                    variant="secondary"
                    onClick={() =>
                      navigate('schedules', { scheduleId: selectedId })
                    }
                  >
                    Zobrazit rozpis
                  </Button>
                  <Button
                    icon="check"
                    disabled={busy}
                    onClick={async () => {
                      if (
                        await perform(
                          'publishSchedule',
                          { id: selectedId },
                          'Rozpis byl zveřejněn.',
                        )
                      )
                        navigate('schedules', { scheduleId: selectedId })
                    }}
                  >
                    Schválit a zveřejnit
                  </Button>
                </div>
              </Card>
            </>
          ) : (
            <Card className="p-8">
              <p className="text-muted">
                Zatím nejsou žádné návrhy. Nejdřív spusť výpočet a počkej na
                jeho dokončení.
              </p>
              <Button className="mt-5" onClick={() => setTab('setup')}>
                Připravit výpočet
              </Button>
            </Card>
          )}
        </div>
      )}
    </>
  )
}
