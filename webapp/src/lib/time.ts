/** The API sends naive UTC datetimes ("2026-12-10T23:30:00"); without a zone JS would read them as local time. */
export function fromUtc(iso: string): Date {
  return new Date(/(Z|[+-]\d\d:\d\d)$/.test(iso) ? iso : `${iso}Z`)
}
