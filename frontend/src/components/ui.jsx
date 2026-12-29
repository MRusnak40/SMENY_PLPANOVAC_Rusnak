import { useEffect, useId, useRef } from 'react'
import { initials } from '../lib/dates'

const paths = {
  calendar:
    'M8 2v4m8-4v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm2 10h2m4 0h2m-8 4h2m4 0h2',
  grid: 'M3 3h7v7H3Zm11 0h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z',
  users:
    'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m20 0v-2a4 4 0 0 0-3-3.87M15 3.13a4 4 0 0 1 0 7.75M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
  clipboard: 'M9 4H5v18h14V4h-4M9 2h6v5H9Zm-2 10h10M7 16h10',
  cpu: 'M6 6h12v12H6Zm3 3h6v6H9ZM9 2v4m6-4v4M9 18v4m6-4v4M2 9h4m-4 6h4m12-6h4m-4 6h4',
  swap: 'M3 7h18l-5-5m5 15H3l5 5',
  download: 'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
  settings:
    'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm0-6v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z',
  arrow: 'm9 5 7 7-7 7',
  back: 'm15 5-7 7 7 7',
  plus: 'M12 5v14M5 12h14',
  close: 'm6 6 12 12M6 18 18 6',
  check: 'm5 12 4 4L19 6',
  search: 'm21 21-5-5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z',
  logout: 'M9 3H3v18h6m6-14 5 5-5 5m5-5H8',
  menu: 'M3 6h18M3 12h18M3 18h18',
  sun: 'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
  moon: 'M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z',
  play: 'm8 4 12 8-12 8V4Z',
  pause: 'M7 4v16M17 4v16',
  restart: 'M3 10a9 9 0 1 1 1 8M3 3v7h7',
  info: 'M12 11v6m0-10h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z',
  eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Zm13 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
}
export function Icon({ name, className = 'size-5' }) {
  return (
    <svg
      className={`shrink-0 ${className}`}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name] || paths.calendar} />
    </svg>
  )
}
export function Button({
  children,
  variant = 'primary',
  icon,
  className = '',
  type = 'button',
  ...props
}) {
  const styles = {
    primary: 'bg-brand text-white hover:bg-brand-dark',
    secondary:
      'border border-line bg-white text-brand hover:border-brand/40 hover:bg-brand-soft',
    ghost: 'text-muted hover:bg-brand-soft hover:text-brand',
    danger: 'bg-red-50 text-red-700 hover:bg-red-100',
    night: 'bg-night text-white hover:bg-night/90',
  }
  return (
    <button
      type={type}
      className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold outline-none focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-45 motion-safe:transition motion-safe:duration-200 motion-safe:active:scale-[.98] ${styles[variant]} ${className}`}
      {...props}
    >
      {icon && <Icon name={icon} className="size-4" />}
      {children}
    </button>
  )
}
export function IconButton({ icon, label, ...props }) {
  return (
    <Button
      variant="secondary"
      className="size-10 p-0"
      aria-label={label}
      title={label}
      {...props}
    >
      <Icon name={icon} className="size-4" />
    </Button>
  )
}
export function Card({ children, className = '' }) {
  return (
    <section className={`rounded-xl border border-line bg-white ${className}`}>
      {children}
    </section>
  )
}
export function SectionTitle({ children, aside }) {
  return (
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-lg font-semibold tracking-tight text-ink">
        {children}
      </h2>
      {aside}
    </div>
  )
}
export function PageHeader({ title, description, children }) {
  return (
    <header className="mb-8 flex flex-wrap items-start justify-between gap-5">
      <div>
        <h1 className="text-[28px] leading-tight font-semibold tracking-[-.025em] text-ink sm:text-[32px]">
          {title}
        </h1>
        {description && (
          <p className="mt-2 text-sm text-muted">{description}</p>
        )}
      </div>
      {children && (
        <div className="flex flex-wrap items-center gap-3">{children}</div>
      )}
    </header>
  )
}
export function Avatar({ name, large = false }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center rounded-full bg-[#edf1f4] font-semibold text-muted ${large ? 'size-16 text-xl' : 'size-10 text-sm'}`}
    >
      {initials(name)}
    </span>
  )
}
export function EmployeeRow({ person, onClick, subtitle }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="group flex w-full items-center gap-3 rounded-lg border border-line bg-white p-3 text-left outline-none hover:border-brand/40 hover:bg-brand-soft/40 focus-visible:ring-2 focus-visible:ring-brand motion-safe:transition-colors"
    >
      <Avatar name={person.name} />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-semibold text-ink">
          {person.name}
        </span>
        <span className="block truncate text-xs text-muted">
          {subtitle || person.profession}
        </span>
      </span>
      <Icon
        name="arrow"
        className="size-4 text-muted/70 motion-safe:transition-transform motion-safe:group-hover:translate-x-0.5"
      />
    </button>
  )
}
const badgeStyles = {
  green: 'bg-[#edf4ef] text-[#42664d]',
  blue: 'bg-brand-soft text-brand',
  amber: 'bg-amber-50 text-amber-800',
  red: 'bg-red-50 text-red-700',
  gray: 'bg-slate-100 text-slate-600',
  purple: 'bg-violet-50 text-violet-700',
}
export function Badge({ children, tone = 'green' }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium whitespace-nowrap ${badgeStyles[tone]}`}
    >
      {children}
    </span>
  )
}
const statuses = {
  pending: ['Čeká na potvrzení', 'amber'],
  draft: ['Připraveno', 'gray'],
  approved: ['Schváleno', 'green'],
  recorded: ['Evidováno', 'blue'],
  rejected: ['Zamítnuto', 'red'],
  cancelled: ['Zrušeno', 'gray'],
  accepted: ['Uskutečněna', 'green'],
  published: ['Zveřejněno', 'green'],
}
export function Status({ value }) {
  const [label, tone] = statuses[value] || [value, 'gray']
  return <Badge tone={tone}>{label}</Badge>
}
export const inputClass =
  'min-h-11 w-full min-w-0 rounded-lg border border-line bg-white px-3 py-2.5 text-sm text-ink outline-none placeholder:text-muted focus:border-brand focus:ring-2 focus:ring-brand/15 disabled:bg-canvas disabled:text-muted motion-safe:transition-shadow'
export function Field({ label, hint, children, className = '' }) {
  return (
    <label
      className={`flex min-w-0 flex-col gap-2 text-sm font-medium text-ink ${className}`}
    >
      <span>{label}</span>
      {children}
      {hint && <span className="text-xs font-normal text-muted">{hint}</span>}
    </label>
  )
}
export function Input({ className = '', ...props }) {
  return <input className={`${inputClass} ${className}`} {...props} />
}
export function Select({ children, ...props }) {
  return (
    <select className={inputClass} {...props}>
      {children}
    </select>
  )
}
export function Check({ label, checked, onChange, disabled = false }) {
  return (
    <label
      className={`flex min-h-10 items-center gap-3 text-sm text-ink ${disabled ? 'opacity-50' : 'cursor-pointer'}`}
    >
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        disabled={disabled}
        className="size-4 shrink-0 accent-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
      />
      {label}
    </label>
  )
}
export function Notice({ children, tone = 'blue' }) {
  return (
    <div
      className={`flex items-start gap-3 rounded-lg px-4 py-3 text-sm leading-relaxed ${tone === 'amber' ? 'bg-amber-50 text-amber-900' : tone === 'red' ? 'bg-red-50 text-red-800' : 'bg-brand-soft/70 text-brand-dark'}`}
    >
      <Icon name="info" className="mt-0.5 size-4" />
      <div>{children}</div>
    </div>
  )
}
export function Empty({ title = 'Zatím tu nic není', description, action }) {
  return (
    <div className="flex flex-col items-center px-6 py-16 text-center">
      <span className="mb-4 rounded-2xl bg-canvas p-4 text-muted">
        <Icon name="calendar" className="size-7" />
      </span>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="mt-2 mb-5 max-w-sm text-sm leading-relaxed text-muted">
        {description}
      </p>
      {action}
    </div>
  )
}
export function Table({ headings, children, minWidth = 'min-w-[640px]' }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-line">
      <table className={`w-full border-collapse text-left text-sm ${minWidth}`}>
        <thead className="border-b border-line bg-canvas/80 text-xs text-muted">
          <tr>
            {headings.map((label) => (
              <th key={label} scope="col" className="px-5 py-4 font-medium">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line bg-white [&_td]:px-5 [&_td]:py-4 [&_tr]:transition-colors [&_tr:hover]:bg-brand-soft/20">
          {children}
        </tbody>
      </table>
    </div>
  )
}
export function Dialog({ title, children, onClose }) {
  const ref = useRef(null)
  const titleId = useId()
  useEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={onClose}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
      className="fixed inset-0 m-auto max-h-[90dvh] w-[calc(100%-2rem)] max-w-lg overflow-y-auto rounded-2xl bg-white p-6 text-ink shadow-xl backdrop:bg-ink/35 backdrop:backdrop-blur-[2px] motion-safe:transition motion-safe:duration-200 motion-safe:starting:translate-y-2 motion-safe:starting:opacity-0"
    >
      <div className="mb-6 flex items-center justify-between gap-4">
        <h2 id={titleId} className="text-xl font-semibold">
          {title}
        </h2>
        <IconButton icon="close" label="Zavřít okno" onClick={onClose} />
      </div>
      {children}
    </dialog>
  )
}
