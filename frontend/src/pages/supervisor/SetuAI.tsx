import { useState, type FormEvent, type ReactNode } from "react"
import { post } from "../../lib/api.ts"
import { useApi } from "../../lib/useApi.ts"
import { Badge, Card, ErrorNote, Field, Notice, Page } from "../../ui/ui.tsx"

type Status = { ai_available: boolean; model: string | null; reason: string | null; reports: Record<string, string> }
type Entry = { id: number; question?: string; title: string; markdown: string; source: "ai" | "standard"; notice?: string | null }

const QUICK: { kind: string; label: string }[] = [
  { kind: "daily", label: "Today's operations report" },
  { kind: "duties", label: "Duties: done, ongoing, uncovered" },
  { kind: "workforce", label: "Attendance and workload" },
  { kind: "fleet", label: "Vehicles, GPS and breakdowns" },
  { kind: "complaints", label: "Pending reports and bottlenecks" },
  { kind: "absence", label: "Absence recovery plan" },
  { kind: "breakdown", label: "Breakdown recovery plan" },
  { kind: "reassign", label: "Reassignment suggestions" },
  { kind: "next_day", label: "Plan for tomorrow" },
]

/** Setu AI: operations reports and proposed plans from current records. It never changes anything. */
export function SetuAI() {
  const status = useApi<Status>("/agent/status")
  const [entries, setEntries] = useState<Entry[]>([])
  const [question, setQuestion] = useState("")
  const [ward, setWard] = useState("")
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  function add(entry: Omit<Entry, "id">) {
    setEntries((current) => [{ ...entry, id: Date.now() }, ...current])
  }

  async function quick(kind: string, label: string) {
    setBusy(kind)
    setError(null)
    try {
      const result = await post<{ title: string; markdown: string }>("/agent/report", { kind, ward: ward.trim() || null })
      add({ title: result.title ?? label, markdown: result.markdown, source: "standard" })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not build the report.")
    } finally {
      setBusy(null)
    }
  }

  async function ask(event: FormEvent) {
    event.preventDefault()
    const text = question.trim()
    if (text.length < 3) return
    setBusy("ask")
    setError(null)
    const history = entries
      .slice(0, 2)
      .reverse()
      .flatMap((entry) => [
        ...(entry.question ? [{ role: "user", content: entry.question }] : []),
        { role: "assistant", content: entry.markdown.slice(0, 1200) },
      ])
      .slice(-6)
    try {
      const result = await post<{ answer: string; source: "ai" | "standard"; notice: string | null }>("/agent/ask", {
        question: ward.trim() ? `${text} (ward: ${ward.trim()})` : text,
        history,
      })
      add({ question: text, title: text, markdown: result.answer, source: result.source, notice: result.notice })
      setQuestion("")
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not answer.")
    } finally {
      setBusy(null)
    }
  }

  return (
    <Page title="Setu AI" subtitle="Operations assistant. It reads current records for your wards and proposes plans. You decide and apply them in the app.">
      <div className="flex flex-wrap items-center gap-2 text-sm" data-testid="agent-status">
        {status.data?.ai_available ? (
          <Badge tone="good">AI on · {status.data.model}</Badge>
        ) : status.data ? (
          <Badge tone="plain">Standard reports only</Badge>
        ) : null}
        {status.data && !status.data.ai_available ? <span className="text-muted">{status.data.reason} Questions get the closest standard report.</span> : null}
      </div>

      <Card className="grid gap-3">
        <h2 className="font-extrabold">Quick reports</h2>
        <p className="text-sm text-muted">Built directly from the database. Every number is counted, not estimated.</p>
        <div className="grid gap-2 sm:grid-cols-3">
          {QUICK.map((item) => (
            <button key={item.kind} type="button" className="btn btn-outline justify-start text-left" disabled={busy !== null} onClick={() => void quick(item.kind, item.label)}>
              {busy === item.kind ? "Working…" : item.label}
            </button>
          ))}
        </div>
        <Field label="Ward (optional)" hint="Narrow a report to one of your wards, for example Ejipura.">
          <input className="input max-w-xs" value={ward} onChange={(event) => setWard(event.target.value)} maxLength={80} />
        </Field>
      </Card>

      <Card className="grid gap-3">
        <form className="grid gap-2" onSubmit={ask}>
          <Field label="Ask a question">
            <textarea
              className="input"
              rows={2}
              maxLength={500}
              placeholder="Who has not checked in, and who can cover their beat?"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
            />
          </Field>
          <button type="submit" className="btn btn-primary w-fit" disabled={busy !== null || question.trim().length < 3}>
            {busy === "ask" ? "Checking current records…" : "Ask Setu AI"}
          </button>
        </form>
        <p className="text-xs text-muted">
          Only operational facts leave the server, with staff names replaced by codes. Photos, phone numbers, emails and locations stay here. Plans are proposals: nothing is changed until a supervisor
          applies it.
        </p>
      </Card>

      {error ? <ErrorNote message={error} /> : null}
      <div className="grid gap-4" data-testid="agent-results">
        {entries.map((entry) => (
          <Result key={entry.id} entry={entry} />
        ))}
      </div>
    </Page>
  )
}

function Result({ entry }: { entry: Entry }) {
  const [copied, setCopied] = useState(false)
  async function copy() {
    try {
      await navigator.clipboard.writeText(entry.markdown)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      setCopied(false)
    }
  }
  function download() {
    const blob = new Blob([entry.markdown], { type: "text/markdown;charset=utf-8" })
    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")
    link.href = url
    link.download = `setu-ai-${entry.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 40)}-${new Date().toISOString().slice(0, 10)}.md`
    link.click()
    URL.revokeObjectURL(url)
  }
  return (
    <Card className="grid gap-2" data-testid="agent-result">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-2">
          {entry.question ? <span className="font-bold">“{entry.question}”</span> : null}
          <Badge tone={entry.source === "ai" ? "info" : "plain"}>{entry.source === "ai" ? "AI answer" : "Standard report"}</Badge>
        </span>
        <span className="flex gap-2">
          <button type="button" className="btn btn-outline !px-3 !py-1 text-xs" onClick={() => void copy()}>
            {copied ? "Copied" : "Copy"}
          </button>
          <button type="button" className="btn btn-outline !px-3 !py-1 text-xs" onClick={download}>
            Download
          </button>
        </span>
      </div>
      {entry.notice ? <Notice tone="warn">{entry.notice}</Notice> : null}
      <Markdown text={entry.markdown} />
    </Card>
  )
}

/** A small, safe renderer for the report format (headings, bullets, tables, bold). No HTML is injected. */
function Markdown({ text }: { text: string }) {
  const blocks: ReactNode[] = []
  const lines = text.split("\n")
  let index = 0
  while (index < lines.length) {
    const line = lines[index]
    if (line.startsWith("|")) {
      const rows: string[][] = []
      while (index < lines.length && lines[index].startsWith("|")) {
        const cells = lines[index].split("|").slice(1, -1).map((cell) => cell.trim())
        if (!cells.every((cell) => /^-+$/.test(cell))) rows.push(cells)
        index += 1
      }
      blocks.push(
        <div key={`t${index}`} className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>{rows[0]?.map((cell, cellIndex) => <th key={cellIndex} className="border-b border-line p-1.5 font-bold">{inline(cell)}</th>)}</tr>
            </thead>
            <tbody>
              {rows.slice(1).map((row, rowIndex) => (
                <tr key={rowIndex}>{row.map((cell, cellIndex) => <td key={cellIndex} className="border-b border-line p-1.5">{inline(cell)}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>,
      )
      continue
    }
    if (line.startsWith("# ")) blocks.push(<h3 key={index} className="text-lg font-extrabold">{inline(line.slice(2))}</h3>)
    else if (line.startsWith("## ")) blocks.push(<h4 key={index} className="mt-2 font-extrabold">{inline(line.slice(3))}</h4>)
    else if (line.startsWith("### ")) blocks.push(<h4 key={index} className="mt-1 font-bold">{inline(line.slice(4))}</h4>)
    else if (/^\s{2,}[-*] /.test(line)) blocks.push(<p key={index} className="ml-8 text-sm">◦ {inline(line.trim().slice(2))}</p>)
    else if (/^[-*] /.test(line)) blocks.push(<p key={index} className="ml-3 text-sm">• {inline(line.slice(2))}</p>)
    else if (/^\d+\. /.test(line)) blocks.push(<p key={index} className="ml-3 text-sm">{inline(line)}</p>)
    else if (line.trim() === "---") blocks.push(<hr key={index} className="border-line" />)
    else if (line.trim()) blocks.push(<p key={index} className="text-sm">{inline(line)}</p>)
    index += 1
  }
  return <div className="grid gap-1">{blocks}</div>
}

function inline(text: string): ReactNode {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) =>
    part.startsWith("**") && part.endsWith("**") ? <strong key={index}>{part.slice(2, -2)}</strong> : part,
  )
}
