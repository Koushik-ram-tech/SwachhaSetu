import { useCallback, useEffect, useState } from "react"
import { api } from "../lib/api.ts"

export type ScenarioRow = {
  id: string
  ward_id: string
  code: string
  scenario_date: string
  time_zone: string
  random_seed: number
  status: string
  provenance: string
}

const STORAGE_KEY = "swachhasetu.scenario"

export function useScenario(wardId?: string) {
  const [scenarios, setScenarios] = useState<ScenarioRow[]>([])
  const [scenarioId, setScenarioId] = useState("")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const choose = useCallback((id: string) => {
    sessionStorage.setItem(STORAGE_KEY, id)
    setScenarioId(id)
  }, [])

  const applyRows = useCallback((rows: ScenarioRow[]) => {
    setScenarios(rows)
    const stored = sessionStorage.getItem(STORAGE_KEY)
    const next = rows.find((row) => row.id === stored)?.id ?? rows[0]?.id ?? ""
    if (next) sessionStorage.setItem(STORAGE_KEY, next)
    setScenarioId(next)
  }, [])

  const reload = useCallback(async () => {
    setError(null)
    const query = wardId ? `?ward_id=${encodeURIComponent(wardId)}` : ""
    const rows = await api<ScenarioRow[]>(`/scenarios${query}`)
    applyRows(rows)
    setLoading(false)
  }, [applyRows, wardId])

  useEffect(() => {
    let active = true
    const query = wardId ? `?ward_id=${encodeURIComponent(wardId)}` : ""
    api<ScenarioRow[]>(`/scenarios${query}`)
      .then((rows) => {
        if (!active) return
        applyRows(rows)
        setLoading(false)
      })
      .catch((caught: unknown) => {
        if (!active) return
        setError(caught instanceof Error ? caught.message : "Operational records could not be loaded.")
        setLoading(false)
      })
    return () => {
      active = false
    }
  }, [applyRows, wardId])

  return {
    scenarios,
    scenarioId,
    scenario: scenarios.find((row) => row.id === scenarioId) ?? null,
    choose,
    reload,
    loading,
    error,
  }
}
