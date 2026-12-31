import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import { calendarDays, monthsAround, shiftTime } from './dates.js'
import {
  defaultSettings,
  overlapsMonth,
  scheduleMonths,
  schedulesForMonth,
  staffingProfiles,
  todayInPrague,
} from './planning.js'

const OriginalDate = Date
afterEach(() => {
  globalThis.Date = OriginalDate
})

test('calendar includes leap day and uses Monday-first complete weeks', () => {
  const days = calendarDays('2028-02')
  assert.equal(days.filter((d) => d.current).length, 29)
  assert.equal(days.length % 7, 0)
  assert.equal(new Date(`${days[0].date}T12:00:00`).getDay(), 1)
  assert.equal(new Set(days.map((d) => d.date)).size, days.length)
})

test('month navigation crosses the year boundary', () => {
  assert.deepEqual(monthsAround('2027-01'), ['2026-12', '2027-01', '2027-02'])
})

test('export shift hours include the overnight boundary', () => {
  assert.equal(shiftTime('day'), '07:00–19:00')
  assert.equal(shiftTime('night'), '19:00–07:00')
})

test('weekday and weekend profiles start independently with all four keys', () => {
  const profiles = staffingProfiles({
    ...defaultSettings,
    dayTotal: 3,
    nightTotal: 1,
  })
  assert.equal(profiles.length, 4)
  profiles[0].total = 7
  assert.equal(profiles[2].total, 3)
  assert.equal(profiles[3].total, 1)
})

test('custom periods remain visible in every month containing shifts', () => {
  const schedules = [
    {
      id: '1',
      month: '2027-12',
      shifts: [{ date: '2027-12-31' }, { date: '2028-01-01' }],
    },
  ]
  assert.deepEqual(scheduleMonths(schedules), ['2027-12', '2028-01'])
  assert.equal(schedulesForMonth(schedules, '2028-01')[0].id, '1')
  assert.equal(schedulesForMonth(schedules, '2028-02').length, 0)
})

test('availability crossing months is listed in both months', () => {
  assert.ok(overlapsMonth('2027-01-30', '2027-02-03', '2027-01'))
  assert.ok(overlapsMonth('2027-01-30', '2027-02-03', '2027-02'))
  assert.equal(overlapsMonth('2027-01-30', '2027-02-03', '2027-03'), false)
})

test('upcoming shifts use the current Prague date instead of UTC', () => {
  globalThis.Date = class extends OriginalDate {
    constructor(...args) {
      super(...(args.length ? args : ['2027-01-31T23:30:00Z']))
    }
  }
  assert.equal(todayInPrague(), '2027-02-01')
})
