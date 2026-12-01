import { useEffect, useState } from "react"
import { apiBlob } from "../lib/api.ts"

export function ComplaintPhoto({
  complaintId,
  alt,
  className,
}: {
  complaintId: string
  alt: string
  className?: string
}) {
  const [url, setUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let objectUrl: string | null = null
    let active = true
    apiBlob(`/complaints/${complaintId}/photograph`)
      .then((blob) => {
        if (!active) return
        objectUrl = URL.createObjectURL(blob)
        setUrl(objectUrl)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "The photograph is not available.")
      })
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [complaintId])

  if (error) return <p className="text-sm text-teal">{error}</p>
  if (!url) return <p className="text-sm text-teal">Loading photograph…</p>
  return <img src={url} alt={alt} className={className ?? "max-h-72 w-full rounded-2xl object-cover"} />
}
