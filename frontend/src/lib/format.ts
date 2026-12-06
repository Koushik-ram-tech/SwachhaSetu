export function when(value: string | null | undefined): string {
  if (!value) return ""
  const date = new Date(value)
  const now = new Date()
  const sameDay = date.toDateString() === now.toDateString()
  const time = date.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" })
  if (sameDay) return `Today, ${time}`
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)
  if (date.toDateString() === yesterday.toDateString()) return `Yesterday, ${time}`
  return date.toLocaleDateString("en-IN", { day: "numeric", month: "short" }) + `, ${time}`
}

export function day(value: string): string {
  const date = new Date(value + "T00:00:00")
  const today = new Date()
  if (date.toDateString() === today.toDateString()) return "Today"
  return date.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })
}

export function todayIso(): string {
  const now = new Date()
  const offset = now.getTimezoneOffset() * 60000
  return new Date(now.getTime() - offset).toISOString().slice(0, 10)
}

export function greeting(name?: string | null): string {
  const hour = new Date().getHours()
  const part = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening"
  const first = (name ?? "").trim().split(/\s+/)[0]
  return first ? `${part}, ${first}` : part
}
