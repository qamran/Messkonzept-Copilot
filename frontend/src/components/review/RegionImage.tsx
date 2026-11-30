import { useEffect, useState } from 'react'

import { loadImage } from '@/lib/review'

/** The rendered source region, fetched with the token and shown from an object URL. */
export function RegionImage({ path, alt }: { path: string; alt: string }) {
  const [src, setSrc] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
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
  }, [path])

  if (failed) return <p className="text-sm text-muted-foreground">The source region is not available.</p>
  if (!src) return <p className="text-sm text-muted-foreground">Loading the source region…</p>
  return <img src={src} alt={alt} className="w-full rounded-md border bg-white" />
}
