import { useEffect, useRef, useState } from 'react'

import { Maximize2, X } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { loadImage } from '@/lib/review'

/** How far below the view a card starts loading its region (MKC-30.8). */
const NEAR_VIEW = '400px'

/**
 * The rendered source region, fetched with the token and shown from an object URL. It loads
 * when the card comes near the view (MKC-30.8), or at once where there is no
 * IntersectionObserver. MKC-30.17: `zoomable` opens it full size (Escape or a click closes it).
 * MKC-595.6: a hairline edge and 2 px radius; the page render keeps its white paper.
 */
export function RegionImage({ path, alt, zoomable = false }: { path: string; alt: string; zoomable?: boolean }) {
  const box = useRef<HTMLDivElement>(null)
  const [near, setNear] = useState(() => typeof IntersectionObserver === 'undefined')
  const [src, setSrc] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)
  const [zoom, setZoom] = useState(false)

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

  useEffect(() => {
    if (!zoom) return
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setZoom(false)
    }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [zoom])

  let body
  if (failed) body = <p className="text-sm text-muted-foreground">The source region is not available.</p>
  else if (!src) body = <p className="text-sm text-muted-foreground">Loading the source region…</p>
  else if (!zoomable) body = <img src={src} alt={alt} className="w-full rounded-[2px] border border-line bg-white" />
  else {
    body = (
      <div className="relative">
        <img
          src={src}
          alt={alt}
          className="w-full cursor-zoom-in rounded-[2px] border border-line bg-white"
          onClick={() => setZoom(true)}
        />
        <Button
          type="button"
          variant="secondary"
          size="icon-sm"
          aria-label="Open the drawing full size"
          title="Open the drawing full size"
          className="absolute top-2 right-2 border-control shadow-sm"
          onClick={() => setZoom(true)}
        >
          <Maximize2 aria-hidden="true" />
        </Button>
        {zoom ? (
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Drawing, full size"
            className="fixed inset-0 z-50 overflow-auto bg-black/85 p-4 sm:p-8"
            onClick={() => setZoom(false)}
          >
            <Button
              type="button"
              variant="secondary"
              size="icon-sm"
              aria-label="Close the drawing"
              className="fixed top-3 right-3"
              autoFocus
              onClick={() => setZoom(false)}
            >
              <X aria-hidden="true" />
            </Button>
            <img src={src} alt={alt} className="mx-auto max-w-none bg-white" onClick={(event) => event.stopPropagation()} />
          </div>
        ) : null}
      </div>
    )
  }
  return <div ref={box}>{body}</div>
}
