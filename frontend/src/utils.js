export const ROLE_ADMIN = 'администратор'
export const ROLE_REGISTRAR = 'регистратор'
export const ROLE_MEDWORKER = 'медработник'

export function pad2(value) {
  return String(value).padStart(2, '0')
}

export function toISODate(date) {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`
}

export function todayISO() {
  return toISODate(new Date())
}

export function monthRange(base = new Date()) {
  const first = new Date(base.getFullYear(), base.getMonth(), 1)
  const last = new Date(base.getFullYear(), base.getMonth() + 1, 0)
  return { date_from: toISODate(first), date_to: toISODate(last) }
}

export function formatDate(value) {
  if (!value) return '—'
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value))
  if (match) return `${match[3]}.${match[2]}.${match[1]}`
  return String(value)
}

export function formatDateRange(from, to) {
  if (!from && !to) return 'Весь период'
  if (from && to && from === to) return formatDate(from)
  return `${from ? formatDate(from) : '…'} — ${to ? formatDate(to) : '…'}`
}

export function emptyToNull(value) {
  if (typeof value !== 'string') return value
  const trimmed = value.trim()
  return trimmed === '' ? null : trimmed
}

export function fullName(person) {
  if (!person) return ''
  if (person.full_name) return person.full_name
  return [person.surname, person.first_name, person.patronymic].filter(Boolean).join(' ')
}

export function roleLabel(roleName) {
  const labels = {
    [ROLE_ADMIN]: 'Администратор',
    [ROLE_REGISTRAR]: 'Регистратор',
    [ROLE_MEDWORKER]: 'Медработник',
  }
  return labels[roleName] || roleName
}

export function dueStatusLabel(status) {
  const labels = {
    never: 'Не проходил',
    overdue: 'Просрочено',
    due: 'Подлежит в периоде',
  }
  return labels[status] || status
}

export function assignmentStatusTone(statusName) {
  if (statusName === 'выполнено') return 'success'
  return 'info'
}

export function examStatusTone(statusName) {
  if (statusName === 'завершен') return 'success'
  if (statusName === 'неявка') return 'danger'
  return 'info'
}
