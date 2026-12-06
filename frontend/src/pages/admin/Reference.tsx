import { useApi } from "../../lib/useApi.ts"
import { Badge, Card, ErrorNote, Loading, Page } from "../../ui/ui.tsx"

type Figure = {
  metric: string
  label: string
  scope: string
  scope_label: string
  value: number
  unit_label: string
  reference_date: string | null
  status_label: string
  title: string
  publisher: string
}
type Payload = { notice: string; figures: Figure[]; zones: { corporation_code: string; name: string }[] }
type Coverage = { corporations: number; wards: number; wards_without_corporation: number; attribution: string }

/** Published municipal figures, kept apart from what happens in SwachhaSetu. */
export function AdminReference() {
  const data = useApi<Payload>("/reference/figures")
  const coverage = useApi<Coverage>("/reference/coverage")
  const groups = new Map<string, Figure[]>()
  for (const figure of data.data?.figures ?? []) {
    const key = `${figure.status_label}|${figure.title}`
    groups.set(key, [...(groups.get(key) ?? []), figure])
  }

  return (
    <Page title="Bengaluru reference" subtitle="Published numbers with their source and date. They are not today's attendance, fleet or activity in SwachhaSetu.">
      {data.error ? <ErrorNote message={data.error} onRetry={data.reload} /> : null}
      {data.loading && !data.data ? <Loading /> : null}
      {coverage.data ? (
        <Card className="grid gap-1">
          <h2 className="font-extrabold">Wards</h2>
          <p className="text-sm">
            {coverage.data.corporations} city corporations and {coverage.data.wards} wards are loaded. Reports are placed in a ward automatically.
          </p>
          <p className="text-xs text-muted">{coverage.data.attribution}</p>
        </Card>
      ) : null}
      {[...groups.entries()].map(([key, figures]) => {
        const [status] = key.split("|")
        const first = figures[0]
        return (
          <Card key={key} className="grid gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-extrabold">{first.title}</h2>
              <Badge tone={status === "current" ? "good" : "plain"}>{status === "current" ? "Current" : "Historical"}</Badge>
            </div>
            <p className="text-xs text-muted">
              {first.publisher}
              {first.reference_date ? ` · as of ${new Date(first.reference_date).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}` : ""}
            </p>
            <ul className="grid gap-1 text-sm">
              {figures.map((figure) => (
                <li key={`${figure.metric}-${figure.scope}`} className="flex justify-between gap-3 border-t border-line pt-1">
                  <span>
                    {figure.label}
                    {figure.scope !== "city" ? <span className="text-muted"> · {figure.scope_label}</span> : null}
                  </span>
                  <span className="font-bold tabular-nums">
                    {figure.value.toLocaleString("en-IN")} {figure.unit_label}
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        )
      })}
      {data.data?.zones.length ? (
        <Card className="grid gap-1">
          <h2 className="font-extrabold">Zones (GBA order, 11 Sep 2025)</h2>
          <p className="text-sm">{data.data.zones.map((zone) => zone.name).join(" · ")}</p>
        </Card>
      ) : null}
    </Page>
  )
}
