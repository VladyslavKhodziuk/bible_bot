import { useCallback, useEffect, useRef, type PointerEvent } from 'react'

const HOLD_MS = 500
const SLOP_PX = 10

/** Pointer handlers for a container whose children carry `data-v`; fires after a still 500 ms hold. */
export function useLongPress(onLong: (verse: number) => void) {
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const from = useRef({ x: 0, y: 0 })
  const cancel = useCallback(() => clearTimeout(timer.current), [])
  useEffect(() => cancel, [cancel])
  return {
    onPointerDown(e: PointerEvent) {
      const verse = Number((e.target as Element).closest<HTMLElement>('[data-v]')?.dataset.v)
      if (!verse) return
      from.current = { x: e.clientX, y: e.clientY }
      timer.current = setTimeout(() => onLong(verse), HOLD_MS)
    },
    onPointerMove(e: PointerEvent) {
      if (Math.hypot(e.clientX - from.current.x, e.clientY - from.current.y) > SLOP_PX) cancel()
    },
    onPointerUp: cancel,
    onPointerCancel: cancel,
    onPointerLeave: cancel,
    onContextMenu: (e: { preventDefault: () => void }) => e.preventDefault(), // no native menu on hold
  }
}
