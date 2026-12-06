import { useEffect, useState } from "react"
import { apiBlob } from "../lib/api.ts"

export function Photo({ path, alt, className = "h-56 w-full rounded-xl object-cover" }: { path: string; alt: string; className?: string }) {
  const [url, setUrl] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    let objectUrl: string | null = null
    setUrl(null)
    setFailed(false)
    apiBlob(path)
      .then((blob) => {
        if (!active) return
        objectUrl = URL.createObjectURL(blob)
        setUrl(objectUrl)
      })
      .catch(() => active && setFailed(true))
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [path])

  if (failed) return <div className={`grid place-items-center bg-soft text-sm text-muted ${className}`}>Photo not available</div>
  if (!url) return <div className={`skeleton ${className}`} aria-label="Loading photo" />
  return (
    <a href={url} target="_blank" rel="noreferrer" title="Open full size">
      <img src={url} alt={alt} className={className} />
    </a>
  )
}
