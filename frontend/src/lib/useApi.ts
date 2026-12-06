import { useCallback, useEffect, useState } from "react"
import { api } from "./api.ts"

export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(Boolean(path))
  const [tick, setTick] = useState(0)

  useEffect(() => {
    if (!path) return
    let active = true
    setLoading(true)
    api<T>(path)
      .then((body) => {
        if (!active) return
        setData(body)
        setError(null)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Something went wrong.")
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [path, tick])

  const reload = useCallback(() => setTick((value) => value + 1), [])
  return { data, error, loading, reload, setData }
}
