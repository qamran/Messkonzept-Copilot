import { useEffect, useRef, useState } from 'react'

import { loadImage } from '@/lib/review'

/** How far below the view a card starts loading its region (MKC-30.8). */
const NEAR_VIEW = '400px'

/**
 * The rendered source region, fetched with the token and shown from an object URL. It loads
 * when the card comes near the view (MKC-30.8), or at once where there is no
 * IntersectionObserver.
 */
export function RegionImage({ path, alt }: { path: string; alt: string }) {
  const box = useRef<HTMLDivElement>(null)
  const [near, setNear] = useState(() => typeof IntersectionObserver === 'undefined')
  const [src, setSrc] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (near || !box.current || typeof IntersectionObserver === 'undefined') return
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          observer.disconnect()
          setNear(true)
        }
      },
      { rootMargin: NEAR_VIEW },
    )
    observer.observe(box.current)
    return () => observer.disconnect()
  }, [near])

  useEffect(() => {
    if (!near) return
    let active = true
    let url: string | null = null
    loadImage(path)
      .then((loaded) => {
        url = loaded
        if (!active) {
          if (loaded) URL.revokeObjectURL(loaded)
          return
        }
        if (loaded) setSrc(loaded)
        else setFailed(true)
      })
      .catch(() => {
        if (active) setFailed(true)
      })
    return () => {
      active = false
      if (url) URL.revokeObjectURL(url)
    }
  }, [path, near])

  let body
  if (failed) body = <p className="text-sm text-muted-foreground">The source region is not available.</p>
  else if (!src) body = <p className="text-sm text-muted-foreground">Loading the source region…</p>
  else body = <img src={src} alt={alt} className="w-full rounded-md border bg-white" />
  return <div ref={box}>{body}</div>
}
