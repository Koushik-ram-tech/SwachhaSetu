import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { Link } from "react-router-dom"
import { apiForm } from "../../lib/api.ts"
import type { Report } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { SIZES, WASTE_TYPES } from "../../lib/waste.ts"
import { Card, ErrorNote, Notice, Page } from "../../ui/ui.tsx"
import { LocationField, type PickedLocation } from "./LocationField.tsx"

type Place = {
  location_match: string
  ward_label: string | null
  corporation_label: string | null
  collection_notes: string[]
  nearby_centres: { name: string; label: string }[]
  attribution: string
}

export function ReportWaste() {
  const key = useRef(crypto.randomUUID())
  const fileInput = useRef<HTMLInputElement | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [location, setLocation] = useState<PickedLocation | null>(null)
  const [description, setDescription] = useState("")
  const [kind, setKind] = useState<string | null>(null)
  const [size, setSize] = useState<string | null>(null)
  const nearby = useApi<{ open: number; being_cleaned: number }>(
    location ? `/public/nearby?lat=${location.lat.toFixed(5)}&lng=${location.lng.toFixed(5)}` : null,
  )
  const place = useApi<Place>(location ? `/geo/place?lat=${location.lat.toFixed(5)}&lng=${location.lng.toFixed(5)}` : null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [created, setCreated] = useState<Report | null>(null)

  useEffect(() => {
    if (!file) return setPreview(null)
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  function pickFile(list: FileList | null) {
    const chosen = list?.[0]
    if (!chosen) return
    if (!chosen.type.startsWith("image/")) return setError("Please choose a photo.")
    if (chosen.size > 5 * 1024 * 1024) return setError("That photo is too large. Please use one under 5 MB.")
    setError(null)
    setFile(chosen)
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (!file) return setError("Add a photo of the waste.")
    if (!location) return setError("Mark where the waste is on the map.")
    setBusy(true)
    setError(null)
    const form = new FormData()
    form.append("photograph", file)
    form.append("latitude", String(location.lat))
    form.append("longitude", String(location.lng))
    form.append("location_source", location.source)
    form.append("idempotency_key", key.current)
    if (description.trim()) form.append("description", description.trim())
    if (kind) form.append("waste_stream", kind)
    if (size) form.append("quantity_category", size)
    try {
      setCreated(await apiForm<Report>("/complaints", form))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Your report could not be sent. Please try again.")
    } finally {
      setBusy(false)
    }
  }

  if (created) {
    return (
      <Page title="Thank you!">
        <Card className="grid justify-items-center gap-3 py-10 text-center">
          <span className="grid h-16 w-16 place-items-center rounded-full bg-good-bg text-3xl text-good">✓</span>
          <p className="text-xl font-extrabold">Your report was sent</p>
          <p className="text-muted">
            Reference <strong className="text-ink" data-testid="complaint-reference">{created.reference}</strong>
          </p>
          <p className="max-w-sm text-muted">A supervisor will review it. You'll see every update in My reports.</p>
          <div className="mt-2 flex flex-wrap justify-center gap-2">
            <Link to={`/app/citizen/reports/${created.id}`} className="btn btn-primary">
              Track this report
            </Link>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => {
                key.current = crypto.randomUUID()
                setCreated(null)
                setFile(null)
                setLocation(null)
                setDescription("")
                setKind(null)
                setSize(null)
              }}
            >
              Report another
            </button>
          </div>
        </Card>
      </Page>
    )
  }

  return (
    <Page title="Report waste" subtitle="Photo, location, send. The rest is optional.">
      <form className="mx-auto grid w-full max-w-2xl gap-4" onSubmit={(event) => void onSubmit(event)}>
        <Card className="grid gap-3">
          <h2 className="text-lg font-extrabold">1. Photo</h2>
          <input
            ref={fileInput}
            type="file"
            accept="image/*"
            capture="environment"
            className="sr-only"
            aria-label="Photo of the waste"
            onChange={(event) => pickFile(event.target.files)}
          />
          {preview ? (
            <div className="grid gap-2">
              <img src={preview} alt="Your photo" className="max-h-80 w-full rounded-xl object-cover" />
              <button type="button" className="btn btn-outline w-fit" onClick={() => fileInput.current?.click()}>
                Change photo
              </button>
            </div>
          ) : (
            <button
              type="button"
              className="grid h-40 place-items-center rounded-xl border-2 border-dashed border-line bg-soft text-muted transition-colors hover:border-gold hover:text-ink"
              onClick={() => fileInput.current?.click()}
            >
              <span className="grid justify-items-center gap-1">
                <span className="text-3xl">📷</span>
                <span className="font-bold text-ink">Take or choose a photo</span>
              </span>
            </button>
          )}
        </Card>

        <Card className="grid gap-3">
          <h2 className="text-lg font-extrabold">2. Where is it?</h2>
          <LocationField value={location} onChange={setLocation} />
          <Notice tone="plain">
            SwachhaSetu is an independent academic application, not an official municipal complaint system. For an official complaint call 1533 or use Sahaaya 2.0.
          </Notice>
          {place.data ? (
            <div className="grid gap-1 rounded-xl border border-line p-3 text-sm" data-testid="ward-info">
              <span className="font-bold">
                {place.data.location_match === "matched"
                  ? `${place.data.ward_label}${place.data.corporation_label ? `, ${place.data.corporation_label}` : ""}`
                  : "This spot could not be placed in a single ward. A supervisor will check it."}
              </span>
              {place.data.collection_notes.map((line) => (
                <span key={line}>Collection: {line}</span>
              ))}
              {place.data.nearby_centres.length ? (
                <span>
                  Dry waste centres within 2 km: {place.data.nearby_centres.map((centre) => centre.name).join(", ")}.{" "}
                  <span className="text-muted">({place.data.nearby_centres[0].label})</span>
                </span>
              ) : null}
              <span className="text-xs text-muted">{place.data.attribution}</span>
            </div>
          ) : null}
          {location && nearby.data && nearby.data.open > 0 ? (
            <Notice tone="plain">
              {nearby.data.open === 1 ? "Someone has already reported a spot" : `${nearby.data.open} reports are already open`} within 100 m of here
              {nearby.data.being_cleaned > 0 ? ", and a crew is assigned" : ""}. If it's the same waste you don't need to report it again, but you
              still can. Repeats help the supervisor see how big the problem is.
            </Notice>
          ) : null}
        </Card>

        <Card className="grid gap-4">
          <h2 className="text-lg font-extrabold">
            3. What is it? <span className="text-sm font-semibold text-muted">(optional, helps send the right crew)</span>
          </h2>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3" role="group" aria-label="Type of waste">
            {WASTE_TYPES.map((type) => (
              <button key={type.code} type="button" className="choice" aria-pressed={kind === type.code} onClick={() => setKind(kind === type.code ? null : type.code)}>
                <span className="text-xl" aria-hidden="true">
                  {type.icon}
                </span>
                <span className="text-sm font-bold">{type.label}</span>
                <small>{type.hint}</small>
              </button>
            ))}
          </div>
          {kind === "special_care" ? (
            <Notice tone="warn">Please don't touch it. Keep children and animals away. The crew will be told to bring safety gear.</Notice>
          ) : null}
          <div className="grid grid-cols-3 gap-2" role="group" aria-label="How much">
            {SIZES.map((option) => (
              <button key={option.code} type="button" className="choice" aria-pressed={size === option.code} onClick={() => setSize(size === option.code ? null : option.code)}>
                <span className="text-sm font-bold">{option.label}</span>
                <small>{option.hint}</small>
              </button>
            ))}
          </div>
        </Card>

        <Card className="grid gap-3">
          <h2 className="text-lg font-extrabold">
            4. Anything to add? <span className="text-sm font-semibold text-muted">(optional)</span>
          </h2>
          <textarea
            className="input"
            rows={3}
            maxLength={1000}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="For example: near the bus stop, behind the temple, very large pile…"
          />
        </Card>

        {error ? <ErrorNote message={error} /> : null}
        <button className="btn btn-primary btn-big" type="submit" disabled={busy}>
          {busy ? "Sending…" : "Send report"}
        </button>
      </form>
    </Page>
  )
}
