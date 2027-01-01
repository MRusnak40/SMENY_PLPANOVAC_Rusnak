export const defaultSettings = { // vychozi hodnoty slouzi formulari; samy nevytvareji ulozene nastaveni v databazi.
  dayTotal: 0,
  nightTotal: 0,
  dayDoctors: 0,
  nightDoctors: 0,
  dayNurses: 0,
  nightNurses: 0,
  cutoffDays: 7,
  coverage: 'weekdays',
  limitScope: 'week',
  minDay: 0,
  maxDay: 7,
  minNight: 0,
  maxNight: 7,
  minTotal: 0,
  maxTotal: 14,
  maxHours: 168,
  maxConsecutiveDays: 7,
  maxConsecutiveNights: 7,
  restEnabled: true,
  restHours: 12,
  noDouble: true,
  noDayAfterNight: true,
  qualification: '',
  qualificationDay: 0,
  qualificationNight: 0,
  coverageProfiles: [],
  limitRules: [],
}
// ze zakladniho obsazeni vytvorim ctyri profily: vsedni den a vikend, denni a nocni.
export function staffingProfiles(settings) {
  return ['weekdays', 'weekends'].flatMap((dayKind) =>
    ['day', 'night'].map((shiftType) => ({
      dayKind,
      shiftType,
      total: settings[`${shiftType}Total`],
      doctors: settings[`${shiftType}Doctors`],
      nurses: settings[`${shiftType}Nurses`],
      qualification: settings.qualification || null,
      qualificationCount:
        settings[
          shiftType === 'day' ? 'qualificationDay' : 'qualificationNight'
        ],
    })),
  )
}
// zohlednim i mesice skutecnych smen, aby sel zobrazit rozpis pres hranici mesice.
export const scheduleMonths = (schedules) =>
  [
    ...new Set(
      schedules.flatMap((s) => [
        s.month,
        ...s.shifts.map((shift) => shift.date.slice(0, 7)),
      ]),
    ),
  ].sort()
// do pohledu zaradim rozpis, ktery ma v danem mesici alespon jednu smenu.
export const schedulesForMonth = (schedules, month) =>
  schedules.filter(
    (s) =>
      s.month === month ||
      s.shifts.some((shift) => shift.date.startsWith(month)),
  )
// intervaly porovnavam jako ISO datumy YYYY-MM-DD, jejich poradi odpovida datumum.
export const overlapsMonth = (from, to, month) =>
  from <= `${month}-31` && to >= `${month}-01`
// dnesni datum pocitam v Praze, aby uzaverka souhlasila s casovym pasmem backendu.
export function todayInPrague() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Europe/Prague',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date())
  const part = (type) => parts.find((p) => p.type === type).value
  return `${part('year')}-${part('month')}-${part('day')}`
}
