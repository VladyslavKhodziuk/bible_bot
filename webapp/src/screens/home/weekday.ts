const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

/** Weekday in an IANA zone: Monday = 1 … Sunday = 7 (matches verse-bg-N); UTC if the zone is unknown. */
export function weekdayIn(timeZone: string, now: Date = new Date()): number {
  let fmt: Intl.DateTimeFormat
  try {
    fmt = new Intl.DateTimeFormat('en-US', { weekday: 'short', timeZone })
  } catch {
    fmt = new Intl.DateTimeFormat('en-US', { weekday: 'short', timeZone: 'UTC' })
  }
  return DAYS.indexOf(fmt.format(now)) + 1
}
