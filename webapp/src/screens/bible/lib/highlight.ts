export function splitHighlight(text: string, start: number, len: number): [string, string, string] {
  if (len <= 0) return [text, '', '']
  return [text.slice(0, start), text.slice(start, start + len), text.slice(start + len)]
}
