import { useEffect, useState } from "react"
import { post } from "../../lib/api.ts"
import { useApi } from "../../lib/useApi.ts"
import { Photo } from "../../ui/Photo.tsx"

type Box = { band: "advisory" | "uncertain"; xyxy_normalized: [number, number, number, number] }

type Analysis = {
  status: "pending" | "processing" | "completed" | "failed" | "unavailable"
  error_class?: string | null
  advisory_count: number
  uncertain_count: number
  advisory_detections: Box[]
  uncertain_detections: Box[]
}

const WORKING = ["pending", "processing"]

/**
 * Optional photo check from the existing litter detector (Stage 5, D43).
 * Shows nothing when detection is switched off on the server. Advisory only:
 * it never changes the report, the crew or the vehicle.
 */
export function PhotoCheck({ complaintId }: { complaintId: string }) {
  const analysis = useApi<Analysis>(`/complaints/${complaintId}/analysis`)
  const [open, setOpen] = useState(false)
  const [showFaint, setShowFaint] = useState(false)
  const [retrying, setRetrying] = useState(false)
  const status = analysis.data?.status
  const { reload } = analysis

  // While the check is running, look again every few seconds (for up to about a minute).
  const [polls, setPolls] = useState(0)
  useEffect(() => {
    if (!status || !WORKING.includes(status) || polls >= 20) return
    const timer = window.setTimeout(() => {
      setPolls((value) => value + 1)
      reload()
    }, 3000)
    return () => window.clearTimeout(timer)
  }, [status, polls, reload])

  // Detection is off, the photo was never queued, or the API is unreachable: keep the page clean (D43).
  if (!analysis.data || status === "unavailable") return null
  const data = analysis.data
  const marked = data.advisory_count
  const faint = data.uncertain_count

  async function retry() {
    setRetrying(true)
    try {
      analysis.setData(await post<Analysis>(`/complaints/${complaintId}/analysis/retry`))
      setPolls(0)
    } catch {
      analysis.reload()
    } finally {
      setRetrying(false)
    }
  }

  const summary = WORKING.includes(data.status)
    ? "Checking the photo…"
    : data.status === "failed"
      ? "The photo check didn't finish."
      : marked > 0
        ? `Possible litter marked in ${marked} place${marked === 1 ? "" : "s"}.`
        : "Nothing marked. That doesn't mean the spot is clean."

  const boxes = data.status === "completed" ? [...data.advisory_detections, ...(showFaint ? data.uncertain_detections : [])] : []

  return (
    <div className="rounded-xl border border-line" data-testid="photo-check">
      <button
        type="button"
        className="flex w-full items-center justify-between gap-3 px-3.5 py-3 text-left"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        <span className="grid gap-0.5">
          <span className="flex items-center gap-2 text-sm font-extrabold">
            {WORKING.includes(data.status) ? <span className="live-dot" aria-hidden="true" /> : <span aria-hidden="true">🔍</span>}
            Photo check
            <span className="chip !py-0 text-[0.68rem]">Suggestion</span>
          </span>
          <span className="text-sm text-muted">{summary}</span>
        </span>
        <span className={`text-muted transition-transform ${open ? "rotate-180" : ""}`} aria-hidden="true">
          ▾
        </span>
      </button>

      {open ? (
        <div className="grid gap-3 border-t border-line p-3.5">
          {data.status === "completed" ? (
            <div className="relative leading-none">
              <Photo path={`/complaints/${complaintId}/photograph`} alt="Reported waste with marked areas" className="block h-auto w-full rounded-lg" />
              <svg className="pointer-events-none absolute inset-0 h-full w-full" viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true">
                {boxes.map((box, index) => {
                  const [x1, y1, x2, y2] = box.xyxy_normalized
                  const strong = box.band === "advisory"
                  return (
                    <rect
                      key={index}
                      x={x1}
                      y={y1}
                      width={Math.max(0, x2 - x1)}
                      height={Math.max(0, y2 - y1)}
                      fill={strong ? "rgb(205 186 150 / 0.18)" : "none"}
                      stroke={strong ? "#e0b860" : "#ffffff"}
                      strokeWidth={strong ? 2.5 : 1.5}
                      strokeDasharray={strong ? undefined : "5 4"}
                      vectorEffect="non-scaling-stroke"
                      rx="0.004"
                    />
                  )
                })}
              </svg>
            </div>
          ) : null}
          {data.status === "completed" && faint > 0 ? (
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={showFaint} onChange={(event) => setShowFaint(event.target.checked)} />
              Also show {faint} less certain area{faint === 1 ? "" : "s"} (dashed)
            </label>
          ) : null}
          {data.status === "failed" ? (
            <button type="button" className="btn btn-outline w-fit" disabled={retrying} onClick={() => void retry()}>
              {retrying ? "Trying again…" : "Try again"}
            </button>
          ) : null}
          <p className="text-xs text-muted">
            An automatic suggestion to help you look at the photo. It can miss things and does not change the report, the crew or the vehicle.
          </p>
        </div>
      ) : null}
    </div>
  )
}
