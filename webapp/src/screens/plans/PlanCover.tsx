import { useState } from 'react'

/** Cover photo; a gradient shows when the file is missing. */
export function PlanCover({ src, className = '' }: { src: string; className?: string }) {
  const [broken, setBroken] = useState(false)
  return (
    <div className={`plan-cover ${className}`} aria-hidden="true">
      {!broken && <img src={src} alt="" loading="lazy" onError={() => setBroken(true)} />}
    </div>
  )
}
