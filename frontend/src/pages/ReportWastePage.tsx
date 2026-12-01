import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { Link } from "react-router-dom"
import { LocationPicker } from "../components/LocationPicker.tsx"
import { api, apiForm } from "../lib/api.ts"
import { insideExtent, type Complaint, type StudyArea } from "../lib/complaints.ts"

type Draft = {
  description: string
  latitude: number | null
  longitude: number | null
  source: "device" | "map" | null
}

const emptyDraft: Draft = { description: "", latitude: null, longitude: null, source: null }

export function ReportWastePage() {
  const idempotency = useRef(crypto.randomUUID())
  const fileInput = useRef<HTMLInputElement | null>(null)
  const [area, setArea] = useState<StudyArea | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [draft, setDraft] = useState<Draft>(emptyDraft)
  const [geoNote, setGeoNote] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [created, setCreated] = useState<Complaint | null>(null)

  useEffect(() => {
    api<StudyArea>("/complaints/study-area")
      .then(setArea)
      .catch((caught: unknown) => setError(caught instanceof Error ? caught.message : "The map could not be loaded."))
  }, [])

  useEffect(() => {
    if (!file) {
      setPreview(null)
      return
    }
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  function onFile(next: FileList | null) {
    const chosen = next?.[0]
    if (!chosen) return
    if (!chosen.type.startsWith("image/")) {
      setError("Choose a JPEG, PNG, or WebP photograph.")
      return
    }
    if (chosen.size > 5 * 1024 * 1024) {
      setError("The photograph must be 5 MB or smaller.")
      return
    }
    setError(null)
    setFile(chosen)
  }

  function useDeviceLocation() {
    if (!navigator.geolocation) {
      setGeoNote("This browser cannot share a device location. Select a point on the map.")
      return
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setDraft((current) => ({
          ...current,
          latitude: Number(position.coords.latitude.toFixed(6)),
          longitude: Number(position.coords.longitude.toFixed(6)),
          source: "device",
        }))
        setGeoNote("Device location recorded. You can still correct it on the map.")
      },
      () => {
        setGeoNote("Location permission was denied or unavailable. Select a point on the map.")
      },
      { enableHighAccuracy: true, timeout: 8000 },
    )
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (busy || created) return
    if (!file || draft.latitude == null || draft.longitude == null || !draft.source) {
      setError("Add a photograph and confirm a location before submitting.")
      return
    }
    setBusy(true)
    setError(null)
    const form = new FormData()
    form.append("photograph", file)
    form.append("latitude", String(draft.latitude))
    form.append("longitude", String(draft.longitude))
    form.append("location_source", draft.source)
    form.append("idempotency_key", idempotency.current)
    if (draft.description.trim()) form.append("description", draft.description.trim())
    try {
      const body = await apiForm<Complaint>("/complaints", form)
      setCreated(body)
    } catch (caught: unknown) {
      const detail = caught instanceof Error ? caught.message : "The report could not be sent."
      setError(`${detail} Your entries were kept.`)
    } finally {
      setBusy(false)
    }
  }

  if (created) {
    return (
      <section className="mx-auto grid max-w-lg gap-4">
        <div>
          <p className="app-page-kicker">Citizen</p>
          <h1 className="app-page-title">Report received</h1>
          <p className="app-page-lead">
            This is a SwachhaSetu research record. It was not filed with BBMP, BSWML, GBA, or 1533.
          </p>
        </div>
        <article className="surface grid gap-3 p-5" role="status">
          <p>
            Reference <strong data-testid="complaint-reference">{created.reference}</strong>
          </p>
          <p>{created.status_label}</p>
          <p className="text-sm text-teal">{created.location_note}</p>
        </article>
        <Link className="btn btn-primary" to={`/app/citizen/complaints/${created.id}`}>
          Open this complaint
        </Link>
      </section>
    )
  }

  const inBox = area && draft.latitude != null && draft.longitude != null && insideExtent(draft.latitude, draft.longitude, area)

  return (
    <section className="mx-auto grid max-w-lg gap-4">
      <div>
        <p className="app-page-kicker">Citizen</p>
        <h1 className="app-page-title">Report waste</h1>
        <p className="app-page-lead">
          Photograph accumulated waste, confirm a location, and add an optional note. Do not estimate kilograms or crew
          size. This is not an official municipal complaint.
        </p>
      </div>
      <form className="surface grid gap-4 p-5" onSubmit={onSubmit}>
        <label className="grid gap-1 text-sm">
          Photograph
          <input
            ref={fileInput}
            type="file"
            accept="image/jpeg,image/png,image/webp,image/*"
            capture="environment"
            onChange={(event) => onFile(event.target.files)}
          />
        </label>
        {preview ? (
          <div className="grid gap-2">
            <img src={preview} alt="Selected waste photograph preview" className="max-h-56 w-full rounded-2xl object-cover" />
            <button
              type="button"
              className="btn btn-ghost w-fit"
              onClick={() => {
                setFile(null)
                if (fileInput.current) fileInput.current.value = ""
              }}
            >
              Remove photograph
            </button>
          </div>
        ) : null}

        <div className="grid gap-2">
          <p className="text-sm font-medium">Location</p>
          <button type="button" className="btn btn-ghost w-fit" onClick={useDeviceLocation}>
            Use my device location
          </button>
          {geoNote ? <p className="text-sm text-teal">{geoNote}</p> : null}
          {area ? (
            <LocationPicker
              latitude={draft.latitude}
              longitude={draft.longitude}
              area={area}
              onPick={(lat, lng) => setDraft((current) => ({ ...current, latitude: lat, longitude: lng, source: "map" }))}
            />
          ) : (
            <p className="text-sm text-teal">Loading the research map…</p>
          )}
          {draft.latitude != null && draft.longitude != null ? (
            <p data-testid="selected-coordinates">
              {draft.latitude.toFixed(6)}, {draft.longitude.toFixed(6)} ({draft.source})
            </p>
          ) : (
            <p className="text-sm text-teal">Tap the map or allow device location.</p>
          )}
          {area ? (
            <p className="text-sm text-teal">
              {inBox
                ? "Inside the approximate research rectangle. That box is not an official Ward 148 boundary."
                : draft.latitude != null
                  ? "Outside the approximate research rectangle. A supervisor must assign a ward if the report is accepted."
                  : area.note}
            </p>
          ) : null}
          <p className="text-xs text-teal">{area?.attribution}</p>
        </div>

        <label className="grid gap-1 text-sm">
          Optional description
          <textarea
            rows={3}
            maxLength={1000}
            value={draft.description}
            onChange={(event) => setDraft((current) => ({ ...current, description: event.target.value }))}
            placeholder="What you can see from the street. Do not include names of neighbours."
          />
        </label>

        {error ? (
          <p className="rounded-xl border border-alert/30 bg-red-50 px-3 py-2 text-sm text-alert" role="alert">
            {error}
          </p>
        ) : null}

        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? "Submitting…" : "Submit report"}
        </button>
      </form>
    </section>
  )
}
