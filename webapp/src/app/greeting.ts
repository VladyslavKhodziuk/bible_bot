export type DayPart = 'morning' | 'day' | 'evening' | 'night'

export function dayPart(hour: number): DayPart {
  if (hour >= 5 && hour <= 11) return 'morning'
  if (hour >= 12 && hour <= 17) return 'day'
  if (hour >= 18 && hour <= 22) return 'evening'
  return 'night'
}

/** Current hour (0-23) in an IANA zone; UTC if the zone is unknown. */
export function hourIn(timeZone: string, now: Date = new Date()): number {
  const opts: Intl.DateTimeFormatOptions = { hour: 'numeric', hourCycle: 'h23' }
  let fmt: Intl.DateTimeFormat
  try {
    fmt = new Intl.DateTimeFormat('en-GB', { ...opts, timeZone })
  } catch {
    fmt = new Intl.DateTimeFormat('en-GB', { ...opts, timeZone: 'UTC' })
  }
  return Number(fmt.format(now))
}
