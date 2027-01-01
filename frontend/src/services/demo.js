// vymyslena data pro vyvoj rozhrani. tento adapter nehleda ani neoveruje rozpisy.
import { calendarDays } from '../lib/dates'

const people = [
  [
    'anna',
    'Anna Nováková',
    'Lékařka',
    'doctor',
    ['Interní lékařství', 'Urgentní medicína'],
  ],
  ['petr', 'Petr Svoboda', 'Lékař', 'doctor', ['Chirurgie']],
  ['eva', 'Eva Dvořáková', 'Lékařka', 'doctor', ['Interní lékařství']],
  ['tomas', 'Tomáš Černý', 'Lékař', 'doctor', ['Anesteziologie']],
  [
    'lucie',
    'Lucie Procházková',
    'Zdravotní sestra',
    'nurse',
    ['Intenzivní péče'],
  ],
  [
    'barbora',
    'Barbora Veselá',
    'Zdravotní sestra',
    'nurse',
    ['Všeobecná sestra'],
  ],
  [
    'martina',
    'Martina Hájková',
    'Zdravotní sestra',
    'nurse',
    ['Všeobecná sestra'],
  ],
  ['jakub', 'Jakub Němec', 'Zdravotní bratr', 'nurse', ['Intenzivní péče']],
].map(([id, name, profession, professionType, qualifications]) => ({
  id,
  name,
  profession,
  professionType,
  qualifications,
  email: `${id}@smeny.demo`,
  role: 'staff',
  active: true,
}))

export const demoAccounts = [
  {
    id: 'jan',
    name: 'Jan Král',
    email: 'jan@smeny.demo',
    role: 'admin',
    profession: 'Vedení',
  },
  ...people,
]
// zde skladam jen ukazkovy rozpis pro rozhrani, nikoli vysledek skutecneho algoritmu.
function makeSchedule(
  month,
  id = month,
  status = 'published',
  name = 'Zveřejněný rozpis',
) {
  const pairs = [
    ['anna', 'barbora'],
    ['petr', 'martina'],
    ['eva', 'jakub'],
    ['tomas', 'lucie'],
  ]
  return {
    id,
    month,
    status,
    name,
    shifts: calendarDays(month)
      .filter((d) => d.current)
      .flatMap(({ date, day }) =>
        ['day', 'night'].map((type, i) => ({
          id: `${id}-${date}-${type}`,
          date,
          type,
          employeeIds: [
            ...pairs[
              month === '2027-01' && day === 15 ? i * 2 : (day - 1 + i * 2) % 4
            ],
          ],
        })),
      ),
  }
}
const state = {
  employees: structuredClone(people),
  schedules: [makeSchedule('2027-01')],
  requests: [
    {
      id: 'r1',
      employeeId: 'eva',
      type: 'Nedostupnost',
      from: '2027-02-06',
      to: '2027-02-06',
      shiftType: 'both',
      status: 'pending',
    },
    {
      id: 'r2',
      employeeId: 'petr',
      type: 'Preference denní',
      from: '2027-02-08',
      to: '2027-02-08',
      shiftType: 'day',
      status: 'pending',
    },
    {
      id: 'r3',
      employeeId: 'anna',
      type: 'Preferovaná spolupráce',
      from: '2027-02-01',
      to: '2027-02-28',
      colleagueId: 'barbora',
      shiftType: 'both',
      status: 'pending',
    },
    {
      id: 'r4',
      employeeId: 'anna',
      type: 'Dovolená',
      from: '2027-02-21',
      to: '2027-02-22',
      shiftType: 'both',
      status: 'recorded',
    },
    {
      id: 'r5',
      employeeId: 'tomas',
      type: 'Preference noční',
      from: '2027-02-12',
      to: '2027-02-12',
      shiftType: 'night',
      status: 'approved',
    },
    {
      id: 'r6',
      employeeId: 'lucie',
      type: 'Preferovaná spolupráce',
      from: '2027-02-01',
      to: '2027-02-28',
      colleagueId: 'eva',
      shiftType: 'both',
      status: 'rejected',
    },
    {
      id: 'r7',
      employeeId: 'anna',
      type: 'Preference denní',
      from: '2027-02-08',
      to: '2027-02-08',
      shiftType: 'day',
      status: 'draft',
    },
  ],
  swaps: [
    {
      id: 's1',
      senderId: 'eva',
      recipientIds: ['anna'],
      offeredShiftId: '2027-01-2027-01-15-night',
      targetShiftIds: ['2027-01-2027-01-13-day'],
      status: 'pending',
    },
    {
      id: 's2',
      senderId: 'anna',
      recipientIds: ['petr'],
      offeredShiftId: '2027-01-2027-01-17-day',
      targetShiftIds: ['2027-01-2027-01-18-day'],
      status: 'pending',
    },
    {
      id: 's3',
      senderId: 'petr',
      recipientIds: ['tomas'],
      offeredShiftId: '2027-01-2027-01-10-day',
      targetShiftIds: ['2027-01-2027-01-12-night'],
      status: 'accepted',
    },
  ],
  settings: {
    dayTotal: 2,
    nightTotal: 2,
    dayDoctors: 1,
    nightDoctors: 1,
    dayNurses: 1,
    nightNurses: 1,
    cutoffDays: 7,
    coverage: 'weekdays',
    limitScope: 'week',
    minDay: 0,
    maxDay: 5,
    minNight: 0,
    maxNight: 3,
    minTotal: 0,
    maxTotal: 5,
    maxHours: 60,
    maxConsecutiveDays: 5,
    maxConsecutiveNights: 3,
    restEnabled: true,
    restHours: 12,
    noDouble: true,
    noDayAfterNight: true,
    qualification: 'Interní lékařství',
    qualificationDay: 1,
    qualificationNight: 1,
  },
  job: null,
  planning: { month: '2027-02', from: '2027-02-01', to: '2027-02-28', cutoff: '2027-01-25', closed: false },
}
let currentUser = null
const passwords = {}
const requireUser = () => {
  if (!currentUser) throw new Error('Nejdřív se přihlas.')
  return currentUser
}
const requireAdmin = () => {
  if (requireUser().role !== 'admin')
    throw new Error('Tato akce je dostupná jen vedení.')
}
const wait = () => new Promise((resolve) => setTimeout(resolve, 180))
const nextId = (prefix) => `${prefix}-${crypto.randomUUID()}`
// postup demo vypoctu je casova simulace; fyzicke procesy spousti pouze Python backend.
function updateJob() {
  const job = state.job
  if (!job || job.status !== 'running') return
  const elapsed = job.elapsed + Date.now() - job.resumedAt
  job.found = Math.min(
    job.target,
    Math.floor(elapsed / (job.duration / job.target)),
  )
  if (elapsed >= job.duration) {
    job.status = 'completed'
    job.found = job.target
    job.reason =
      job.mode === 'TIMEOUT' ? 'Ukázkový čas vypršel.' : 'Ukázka dokončena.'
    state.schedules.push(
      ...Array.from({ length: job.target }, (_, i) =>
        makeSchedule(
          job.month,
          `demo-${job.id}-${i + 1}`,
          'draft',
          `Rozpis ${i + 1}`,
        ),
      ),
    )
  }
}

export const demoApi = {
  async login({ email, password }) {
    await wait()
    const user = [
      ...demoAccounts.filter((p) => p.role === 'admin'),
      ...state.employees,
    ].find((p) => p.email === email && p.active !== false)
    if (!user || password !== (passwords[user.id] ?? 'demo123'))
      throw new Error(
        'E-mail nebo heslo není správné. Ukázkové účty mají heslo demo123.',
      )
    currentUser = structuredClone(user)
    return structuredClone(user)
  },
  async logout() {
    currentUser = null
  },
  async loadWorkspace() {
    await wait()
    const user = requireUser()
    updateJob()
    const admin = user.role === 'admin'
    return structuredClone({
      ...state,
      employees: admin
        ? state.employees
        : state.employees.map(
            ({
              id,
              name,
              profession,
              professionType,
              qualifications,
              active,
            }) => ({
              id,
              name,
              profession,
              professionType,
              qualifications,
              active,
            }),
          ),
      requests: state.requests.filter((r) => admin || r.employeeId === user.id),
      swaps: state.swaps.filter((s) =>
        admin
          ? s.status === 'accepted'
          : s.senderId === user.id || s.recipientIds.includes(user.id),
      ),
      schedules: state.schedules.filter(
        (s) => admin || s.status === 'published',
      ),
      settings: admin ? state.settings : null,
      job:
        admin && state.job
          ? {
              ...state.job,
              workers: Array.from(
                { length: state.job.processes },
                (_, index) => ({
                  id: index + 1,
                  status: state.job.status,
                  found:
                    Math.floor(state.job.found / state.job.processes) +
                    (index < state.job.found % state.job.processes ? 1 : 0),
                }),
              ),
            }
          : null,
      referenceDate: '2027-01-13',
      planning: state.planning,
    })
  },
  async saveEmployee(data) {
    requireAdmin()
    await wait()
    if (state.employees.some((p) => p.email === data.email && p.id !== data.id))
      throw new Error('Tento e-mail už používá jiný zaměstnanec.')
    const { password, ...details } = data
    const employee = {
      ...details,
      id: data.id || nextId('employee'),
      role: 'staff',
      active: data.active ?? true,
    }
    state.employees = data.id
      ? state.employees.map((p) =>
          p.id === data.id ? { ...p, ...employee } : p,
        )
      : [...state.employees, employee]
    if (password) passwords[employee.id] = password
    return employee
  },
  async saveRequest(data) {
    const user = requireUser()
    await wait()
    const existing = state.requests.find((r) => r.id === data.id)
    if (existing && user.role !== 'admin' && existing.employeeId !== user.id)
      throw new Error('Tento požadavek nemůžeš upravit.')
    if (user.role !== 'admin' && data.from < '2027-02-01')
      throw new Error('Pro toto období už proběhla uzávěrka.')
    const request = {
      ...data,
      id: data.id || nextId('req'),
      employeeId: user.role === 'admin' ? data.employeeId : user.id,
      status: user.role === 'admin' ? data.status : 'draft',
    }
    state.requests = existing
      ? state.requests.map((r) => (r.id === request.id ? request : r))
      : [...state.requests, request]
    if (state.job?.status === 'running') state.job.stale = true
    return request
  },
  async decideRequest({ id, status }) {
    requireAdmin()
    await wait()
    state.requests = state.requests.map((r) =>
      r.id === id ? { ...r, status } : r,
    )
    if (state.job?.status === 'running') state.job.stale = true
  },
  async submitRequests() {
    const user = requireUser()
    await wait()
    state.requests = state.requests.map((r) =>
      r.employeeId === user.id && r.status === 'draft'
        ? { ...r, status: 'pending' }
        : r,
    )
    if (state.job?.status === 'running') state.job.stale = true
  },
  async saveSettings(settings) {
    requireAdmin()
    await wait()
    state.settings = settings
    if (state.job && ['running', 'paused'].includes(state.job.status))
      state.job.stale = true
  },
  async selectPlanningPeriod({ month, from, to }) {
    requireAdmin()
    const start = from || `${month}-01`
    const end = to || calendarDays(month).filter((d) => d.current).at(-1).date
    const cutoff = new Date(`${start}T12:00:00`)
    cutoff.setDate(cutoff.getDate() - state.settings.cutoffDays)
    const key = `${cutoff.getFullYear()}-${String(cutoff.getMonth() + 1).padStart(2, '0')}-${String(cutoff.getDate()).padStart(2, '0')}`
    state.planning = { month, from: start, to: end, cutoff: key, closed: key <= '2027-01-13' }
    return structuredClone(state.planning)
  },
  async startGeneration(config) {
    requireAdmin()
    await wait()
    state.job = {
      ...config,
      // pracovni procesy v demo rezimu jsou pouze simulace.
      processes: config.processes ?? 1,
      processSelection: config.processes == null ? 'auto' : 'manual',
      activeProcesses: 0,
      id: nextId('job'),
      status: 'running',
      target: config.mode === 'LIMIT' ? Number(config.limit) : 3,
      duration:
        config.mode === 'TIMEOUT' ? Number(config.timeout) * 1000 : 9000,
      elapsed: 0,
      resumedAt: Date.now(),
      found: 0,
      stale: false,
    }
    return state.job
  },
  async controlGeneration({ action }) {
    requireAdmin()
    await wait()
    const job = state.job
    if (!job) throw new Error('Žádný výpočet není spuštěný.')
    if (action === 'pause' && job.status === 'running') {
      job.elapsed += Date.now() - job.resumedAt
      job.status = 'paused'
    }
    if (action === 'resume' && job.status === 'paused') {
      job.resumedAt = Date.now()
      job.status = 'running'
    }
    if (action === 'stop') {
      job.status = 'stopped'
      job.reason = 'Ukázka zastavena uživatelem.'
    }
  },
  async publishSchedule({ id }) {
    requireAdmin()
    await wait()
    const schedule = state.schedules.find((s) => s.id === id)
    if (!schedule) throw new Error('Rozpis nebyl nalezen.')
    state.schedules = state.schedules.map((s) =>
      s.month === schedule.month
        ? { ...s, status: s.id === id ? 'published' : 'draft' }
        : s,
    )
  },
  async updateShift({ id, employeeIds }) {
    requireAdmin()
    await wait()
    state.schedules = state.schedules.map((s) => ({
      ...s,
      shifts: s.shifts.map((shift) =>
        shift.id === id ? { ...shift, employeeIds } : shift,
      ),
    }))
  },
  async findSwapCandidates({ shiftId }) {
    const user = requireUser()
    await wait()
    const shifts = state.schedules
      .filter((s) => s.status === 'published')
      .flatMap((s) => s.shifts)
    const offered = shifts.find(
      (s) => s.id === shiftId && s.employeeIds.includes(user.id),
    )
    if (!offered) throw new Error('Vyber vlastní směnu ve zveřejněném rozpisu.')
    return shifts
      .filter((s) => s.date > offered.date && !s.employeeIds.includes(user.id))
      .slice(0, 10)
      .flatMap((shift) =>
        shift.employeeIds.map((id) => ({
          employee: state.employees.find((p) => p.id === id),
          shift,
        })),
      )
      .filter(
        ({ employee }) =>
          employee.active && employee.professionType === user.professionType,
      )
      .filter(
        (candidate, index, list) =>
          list.findIndex(
            (entry) => entry.employee.id === candidate.employee.id,
          ) === index,
      )
      .slice(0, 4)
  },
  async createSwap({ offeredShiftId, candidates }) {
    const user = requireUser()
    await wait()
    if (!candidates.length) throw new Error('Vyber alespoň jednoho kolegu.')
    state.swaps.push({
      id: nextId('swap'),
      senderId: user.id,
      recipientIds: candidates.map((c) => c.employeeId),
      targetShiftIds: candidates.map((c) => c.shiftId),
      offeredShiftId,
      status: 'pending',
    })
  },
  async respondSwap({ id, action }) {
    const user = requireUser()
    await wait()
    const swap = state.swaps.find((s) => s.id === id)
    if (!swap || swap.status !== 'pending')
      throw new Error('Žádost už byla vyřízena.')
    if (action === 'cancel' && swap.senderId === user.id) {
      swap.status = 'cancelled'
      return
    }
    if (!swap.recipientIds.includes(user.id))
      throw new Error('Tato žádost není určena tobě.')
    if (action === 'reject') {
      // zachova dvojice prijemcu a smen i moznost prijemce videt rozhodnuti.
      swap.declinedIds = [...(swap.declinedIds || []), user.id]
      if (swap.recipientIds.every((id) => swap.declinedIds.includes(id)))
        swap.status = 'rejected'
      return
    }
    if (swap.declinedIds?.includes(user.id))
      throw new Error('Tuto žádost jsi už odmítl/a.')
    if (action !== 'accept') throw new Error('Neplatná akce.')
    const index = swap.recipientIds.indexOf(user.id)
    const shifts = state.schedules.flatMap((s) => s.shifts)
    const offered = shifts.find((s) => s.id === swap.offeredShiftId)
    const target = shifts.find((s) => s.id === swap.targetShiftIds[index])
    if (
      !offered?.employeeIds.includes(swap.senderId) ||
      !target?.employeeIds.includes(user.id)
    )
      throw new Error('Obsazení se změnilo. Vytvoř novou žádost.')
    offered.employeeIds = offered.employeeIds.map((id) =>
      id === swap.senderId ? user.id : id,
    )
    target.employeeIds = target.employeeIds.map((id) =>
      id === user.id ? swap.senderId : id,
    )
    swap.status = 'accepted'
  },
}
