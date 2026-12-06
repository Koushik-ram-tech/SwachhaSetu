import type { ReactNode } from "react"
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
  source: string
  url: string | null
  document_date: string | null
}
type Source = { code: string; publisher: string; title: string; document_date: string | null; licence: string; status_label: string; note: string | null; url: string | null }
type Payload = { notice: string; figures: Figure[]; zones: { corporation_code: string; name: string }[]; sources: Source[] }

const day = (value: string | null) =>
  value ? new Date(value).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "date not given"
const STATUS_TEXT: Record<string, { label: string; tone: "good" | "plain" | "warn" }> = {
  current: { label: "Current (latest published)", tone: "good" },
  historical: { label: "Historical, not today's figure", tone: "plain" },
  current_community_mapped: { label: "Community-mapped", tone: "warn" },
}

function SourceLink({ url, children }: { url: string | null; children: ReactNode }) {
  return url ? (
    <a href={url} target="_blank" rel="noreferrer noopener" className="font-bold underline">
      {children} ↗
    </a>
  ) : (
    <span className="font-bold">{children}</span>
  )
}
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
              <h2 className="font-extrabold">
                <SourceLink url={first.url}>{first.title}</SourceLink>
              </h2>
              <Badge tone={STATUS_TEXT[status]?.tone ?? "plain"}>{STATUS_TEXT[status]?.label ?? status}</Badge>
            </div>
            <p className="text-xs text-muted">
              {first.publisher} · published {day(first.document_date)}
              {first.reference_date ? ` · figures as of ${day(first.reference_date)}` : ""} · source {first.source}
            </p>
            {status !== "current" ? <p className="text-xs text-muted">These numbers describe that year. They are not live municipal data.</p> : null}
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
      {data.data?.sources.length ? (
        <Card className="grid gap-2" data-testid="reference-sources">
          <h2 className="font-extrabold">Sources</h2>
          <ul className="grid gap-2 text-sm">
            {data.data.sources.map((source) => (
              <li key={source.code} className="grid gap-0.5 border-t border-line pt-2">
                <span>
                  <span className="text-muted">{source.code} · </span>
                  <SourceLink url={source.url}>{source.title}</SourceLink>
                </span>
                <span className="text-xs text-muted">
                  {source.publisher} · {day(source.document_date)} · {STATUS_TEXT[source.status_label]?.label ?? source.status_label} · {source.licence}
                  {source.url ? "" : " · no public link recorded"}
                </span>
                {source.note ? <span className="text-xs text-muted">{source.note}</span> : null}
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
      {data.data?.zones.length ? (
        <Card className="grid gap-1">
          <h2 className="font-extrabold">Zones (GBA order, 11 Sep 2025)</h2>
          <p className="text-sm">{data.data.zones.map((zone) => zone.name).join(" · ")}</p>
        </Card>
      ) : null}
    </Page>
  )
}
