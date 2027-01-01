export const weekdays = ['Po', 'Út', 'St', 'Čt', 'Pá', 'So', 'Ne']
export function monthsAround(month) { // pripravim sousedni mesice pro vyber; u dat pouzivam poledne, abych omezil posun dne.
  const date = new Date(`${month}-15T12:00:00`)
  return [-1, 0, 1].map((delta) => {
    const value = new Date(date.getFullYear(), date.getMonth() + delta, 15, 12)
    return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}`
  })
}
export const monthLabel = (month) =>
  new Date(`${month}-15T12:00:00`).toLocaleDateString('cs-CZ', {
    month: 'long',
    year: 'numeric',
  })
export const dateLabel = (date, full = false) =>
  new Date(`${date}T12:00:00`).toLocaleDateString(
    'cs-CZ',
    full
      ? { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }
      : { day: 'numeric', month: 'long' },
  )
export const shiftLabel = (type) => (type === 'day' ? 'Denní' : 'Noční')
export const shiftTime = (type) =>
  type === 'day' ? '07:00–19:00' : '19:00–07:00'
export const initials = (name) =>
  name
    .split(' ')
    .map((word) => word[0])
    .slice(0, 2)
    .join('')
export function calendarDays(month) { // mesic doplnim prazdnymi bunkami, aby prvni den lezel ve spravnem sloupci tydne.
  const first = new Date(`${month}-01T12:00:00`)
  const offset = (first.getDay() + 6) % 7
  const count = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate()
  return Array.from(
    { length: Math.ceil((offset + count) / 7) * 7 },
    (_, index) => {
      const date = new Date(
        first.getFullYear(),
        first.getMonth(),
        index - offset + 1,
        12,
      )
      const key = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
      return { date: key, day: date.getDate(), current: key.startsWith(month) }
    },
  )
}
