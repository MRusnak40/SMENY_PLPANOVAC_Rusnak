import { useState } from 'react'
import { dateLabel, shiftLabel, shiftTime } from '../lib/dates'
import {
  Button,
  Card,
  Check,
  Dialog,
  Empty,
  Icon,
  Notice,
  PageHeader,
  SectionTitle,
  Status,
  Table,
} from '../components/ui'
import { isDemo } from '../services/api'

const findShift = (data, id) =>
  data.schedules.flatMap((s) => s.shifts).find((s) => s.id === id)
function ShiftText({ shift }) {
  return shift ? (
    <span>
      <span className="block font-medium">{dateLabel(shift.date)}</span>
      <span className="mt-1 block text-xs text-muted">
        {shiftLabel(shift.type)} · {shiftTime(shift.type)}
      </span>
    </span>
  ) : (
    <span className="text-muted">Směna není dostupná</span>
  )
}
// zobrazuji zadosti dostupne dane roli; prava odesilatele a prijemce kontroluje API.
export function SwapsPage({ data, user, navigate, perform, busy, notify }) {
  const admin = user.role === 'admin'
  const received = data.swaps.filter((s) => s.recipientIds.includes(user.id))
  const sent = data.swaps.filter((s) => s.senderId === user.id)
  const person = (id) =>
    data.employees.find((p) => p.id === id)?.name || 'Neznámý zaměstnanec'
  return (
    <>
      <PageHeader
        title="Výměny"
        description={
          admin
            ? 'Přehled uskutečněných výměn'
            : 'Přijaté a odeslané žádosti o výměnu směny'
        }
      >
        {!admin && (
          <Button
            icon="plus"
            onClick={() => {
              navigate('schedules')
              notify('Vyber den a v detailu své směny zvol Vyměnit směnu.')
            }}
          >
            Nová výměna
          </Button>
        )}
      </PageHeader>
      {admin ? (
        <div className="max-w-4xl space-y-5">
          {data.swaps.length ? (
            data.swaps.map((swap, index) => (
              <Card key={swap.id} className="p-6">
                <SectionTitle aside={<Status value={swap.status} />}>
                  Výměna {index + 1}
                </SectionTitle>
                <div className="grid items-center gap-5 sm:grid-cols-[1fr_auto_1fr]">
                  <div>
                    <p className="mb-3 text-sm font-medium">
                      {person(swap.senderId)}
                    </p>
                    <ShiftText shift={findShift(data, swap.offeredShiftId)} />
                  </div>
                  <Icon name="swap" className="size-6 text-brand" />
                  <div>
                    <p className="mb-3 text-sm font-medium">
                      {swap.recipientIds.map(person).join(', ')}
                    </p>
                    <ShiftText
                      shift={findShift(data, swap.targetShiftIds[0])}
                    />
                  </div>
                </div>
              </Card>
            ))
          ) : (
            <Card>
              <Empty title="Žádné uskutečněné výměny" />
            </Card>
          )}
          <p className="text-sm text-muted">
            Zobrazuje se pouze historie uskutečněných výměn.
          </p>
        </div>
      ) : (
        <div className="space-y-9">
          <section>
            <SectionTitle>Přijaté žádosti</SectionTitle>
            {received.length ? (
              <Table
                headings={[
                  'Od koho',
                  'Nabízená směna',
                  'Moje směna',
                  'Stav',
                  'Akce',
                ]}
              >
                {received.map((swap) => (
                  <tr key={swap.id}>
                    <td className="font-medium">{person(swap.senderId)}</td>
                    <td>
                      <ShiftText shift={findShift(data, swap.offeredShiftId)} />
                    </td>
                    <td>
                      <ShiftText
                        shift={findShift(
                          data,
                          swap.targetShiftIds[
                            swap.recipientIds.indexOf(user.id)
                          ],
                        )}
                      />
                    </td>
                    <td>
                      <Status value={swap.status} />
                    </td>
                    <td>
                      <Button
                        variant="ghost"
                        onClick={() => navigate('swap-detail', { id: swap.id })}
                      >
                        Detail
                        <Icon name="arrow" className="size-4" />
                      </Button>
                    </td>
                  </tr>
                ))}
              </Table>
            ) : (
              <Card>
                <Empty
                  title="Žádné přijaté žádosti"
                  description="Žádosti kolegů o výměnu se objeví tady."
                />
              </Card>
            )}
          </section>
          <section>
            <SectionTitle>Odeslané žádosti</SectionTitle>
            {sent.length ? (
              <Table headings={['Komu', 'Moje směna', 'Stav', 'Akce']}>
                {sent.map((swap) => (
                  <tr key={swap.id}>
                    <td>{swap.recipientIds.map(person).join(', ')}</td>
                    <td>
                      <ShiftText shift={findShift(data, swap.offeredShiftId)} />
                    </td>
                    <td>
                      <Status value={swap.status} />
                    </td>
                    <td>
                      <Button
                        variant="ghost"
                        disabled={busy || swap.status !== 'pending'}
                        onClick={() =>
                          perform(
                            'respondSwap',
                            { id: swap.id, action: 'cancel' },
                            'Žádost byla zrušena.',
                          )
                        }
                      >
                        Zrušit žádost
                      </Button>
                    </td>
                  </tr>
                ))}
              </Table>
            ) : (
              <Card>
                <Empty
                  title="Žádné odeslané žádosti"
                  description="Výměnu zahájíš rozkliknutím své směny v kalendáři."
                />
              </Card>
            )}
          </section>
          <Notice>
            Po přijetí žádosti backend znovu ověří všechna aktivní pravidla obou
            zaměstnanců.
          </Notice>
        </div>
      )}
    </>
  )
}



// ****************************************************************************
// *** povinna originalni funkce [p10.01] | vlastni vymeny [v10] ***
// - nalezeni kandidatu resi backend/services/shifts.py -> find_swap_candidates.
// - odeslani vola swaps.create_swap; prijeti vola swaps.respond_swap se spolecnou transakci.
// ****************************************************************************
// kandidat je dvojice zamestnanec a konkretni protismena, ne pouze jmeno kolegy.
export function SwapCreatePage({ shift, candidates, navigate, perform, busy }) {
  const [selected, setSelected] = useState([])
  async function submit(event) { // vybrane dvojice odeslu jako createSwap; zadost sama jeste nemeni prirazeni smen.
    event.preventDefault()
    const result = await perform(
      'createSwap',
      {
        offeredShiftId: shift.id,
        candidates: selected.map((index) => ({
          employeeId: candidates[index].employee.id,
          shiftId: candidates[index].shift.id,
        })),
      },
      'Žádost o výměnu byla odeslána.',
    )
    if (result) navigate('swaps')
  }
  return (
    <>
      <PageHeader
        title="Vybrat výměnu"
        description={`Moje směna: ${dateLabel(shift.date)} · ${shiftLabel(shift.type).toLowerCase()} ${shiftTime(shift.type)}`}
      />
      <form onSubmit={submit} className="max-w-3xl">
        <Card className="p-6">
          <SectionTitle>Vhodné možnosti výměny</SectionTitle>
          <Notice>
            {isDemo
              ? 'Toto jsou ukázkové možnosti pro vyzkoušení rozhraní. Jejich skutečnou platnost později ověří backend.'
              : 'Zobrazují se jen platné možnosti výměny podle aktuálních pravidel.'}
          </Notice>
          {candidates.length ? (
            <>
              <div className="mt-5 border-b border-line pb-3">
                <Check
                  label="Vybrat všechny vhodné kandidáty"
                  checked={selected.length === candidates.length}
                  onChange={(checked) =>
                    setSelected(checked ? candidates.map((_, i) => i) : [])
                  }
                />
              </div>
              <div className="divide-y divide-line">
                {candidates.map(
                  ({ employee, shift: candidateShift }, index) => (
                    <div
                      key={`${employee.id}-${candidateShift.id}`}
                      className="flex items-center justify-between gap-5 py-5"
                    >
                      <Check
                        label={
                          <span>
                            <span className="block font-medium">
                              {employee.name}
                            </span>
                            <span className="mt-1 block text-xs text-muted">
                              {employee.profession}
                            </span>
                          </span>
                        }
                        checked={selected.includes(index)}
                        onChange={(checked) =>
                          setSelected(
                            checked
                              ? [...selected, index]
                              : selected.filter((i) => i !== index),
                          )
                        }
                      />
                      <div className="text-right">
                        <ShiftText shift={candidateShift} />
                      </div>
                    </div>
                  ),
                )}
              </div>
            </>
          ) : (
            <Empty
              title="Žádné vhodné možnosti"
              description="Zkus jinou směnu nebo se obrať na vedení."
            />
          )}
        </Card>
        <div className="mt-6 flex justify-between gap-4">
          <Button variant="secondary" onClick={() => navigate('schedules')}>
            Zpět
          </Button>
          <Button type="submit" disabled={busy || !selected.length} icon="swap">
            Odeslat žádost ({selected.length})
          </Button>
        </div>
      </form>
    </>
  )
}
// detail ukazuje stav nabidky a dovoluje odeslat rozhodnuti prihlaseneho prijemce.
export function SwapDetailPage({ data, user, id, navigate, perform, busy }) {
  const [confirm, setConfirm] = useState(false)
  const swap = data.swaps.find(
    (s) => s.id === id && s.recipientIds.includes(user.id),
  )
  if (!swap)
    return (
      <Empty
        title="Žádost není dostupná"
        action={
          <Button onClick={() => navigate('swaps')}>Zpět na výměny</Button>
        }
      />
    )
  const sender = data.employees.find((p) => p.id === swap.senderId)
  async function respond(action) { // prijeti, odmitnuti nebo zruseni predam serveru; ten provede pravidla i transakci.
    if (
      await perform(
        'respondSwap',
        { id, action },
        action === 'accept' ? 'Směny byly vyměněny.' : 'Žádost byla odmítnuta.',
      )
    ) {
      setConfirm(false)
      navigate('swaps')
    }
  }
  return (
    <>
      <PageHeader
        title="Detail žádosti o výměnu"
        description={`Přijatá žádost od: ${sender?.name}`}
      />
      <Card className="max-w-3xl space-y-6 p-6">
        <SectionTitle aside={<Status value={swap.status} />}>
          Nabídka výměny
        </SectionTitle>
        <div className="grid gap-5 sm:grid-cols-[1fr_auto_1fr]">
          <div className="rounded-lg bg-canvas p-5">
            <p className="mb-3 text-xs text-muted">Nabízená směna</p>
            <ShiftText shift={findShift(data, swap.offeredShiftId)} />
          </div>
          <span className="flex items-center justify-center">
            <Icon name="swap" className="size-6 text-brand" />
          </span>
          <div className="rounded-lg bg-brand-soft/60 p-5">
            <p className="mb-3 text-xs text-muted">Moje směna</p>
            <ShiftText
              shift={findShift(
                data,
                swap.targetShiftIds[swap.recipientIds.indexOf(user.id)],
              )}
            />
          </div>
        </div>
        {swap.status === 'pending' && !swap.declinedIds?.includes(user.id) && (
          <div className="flex flex-wrap gap-3">
            <Button
              icon="check"
              disabled={busy}
              onClick={() => setConfirm(true)}
            >
              Přijmout žádost
            </Button>
            <Button
              variant="danger"
              disabled={busy}
              onClick={() => respond('reject')}
            >
              Odmítnout žádost
            </Button>
          </div>
        )}
        <Button variant="secondary" onClick={() => navigate('swaps')}>
          Zpět
        </Button>
      </Card>
      {confirm && (
        <Dialog title="Potvrdit výměnu směn?" onClose={() => setConfirm(false)}>
          <p className="mb-6 text-sm leading-relaxed text-muted">
            {isDemo
              ? 'Vymění se směny v ukázkovém rozpisu. Demo neověřuje pracovní limity ani návaznost směn.'
              : 'Server znovu ověří pravidla a při platné výměně prohodí směny jako jednu operaci.'}
          </p>
          <div className="flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setConfirm(false)}>
              Zpět
            </Button>
            <Button disabled={busy} onClick={() => respond('accept')}>
              Potvrdit výměnu
            </Button>
          </div>
        </Dialog>
      )}
    </>
  )
}
