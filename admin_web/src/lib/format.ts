export function formatDateTime(value?: string | null): string {
  if (!value) {
    return '—'
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return '—'
  }
  const parts = new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'UTC',
  }).formatToParts(date)
  const partValue = (type: string) => parts.find((part) => part.type === type)?.value ?? '00'
  return `${partValue('year')}-${partValue('month')}-${partValue('day')} ${partValue('hour')}:${partValue('minute')} UTC`
}

export function formatCurrency(value: number): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value)
}

export function formatScientificCurrency(value: number): string {
  if (value === 0) {
    return '$0'
  }
  const [coefficient, exponent] = value.toExponential(7).split('e')
  const trimmedCoefficient = Number(coefficient).toString()
  return `$${trimmedCoefficient} × 10^${Number(exponent)}`
}

export function formatNumber(value: unknown): string {
  if (typeof value === 'number') {
    return new Intl.NumberFormat('en-US').format(value)
  }
  if (value === null || value === undefined || value === '') {
    return '—'
  }
  return String(value)
}
