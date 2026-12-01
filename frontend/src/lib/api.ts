import { apiBaseUrl, supabase } from "./supabase.ts"

export class ApiError extends Error {
  constructor(message: string) {
    super(message)
    this.name = "ApiError"
  }
}

function detailOf(body: unknown): string {
  if (!body || typeof body !== "object" || !("detail" in body)) return "The request was refused."
  const detail = body.detail
  if (typeof detail === "string") return detail
  if (detail && typeof detail === "object" && "status" in detail) {
    return `The import ended as ${String(detail.status)}.`
  }
  if (detail && typeof detail === "object" && "errors" in detail && Array.isArray(detail.errors)) {
    return detail.errors
      .map((item) => {
        if (!item || typeof item !== "object") return "A required input is missing."
        const code = "code" in item ? String(item.code) : "missing_input"
        const itemDetail = "detail" in item ? String(item.detail) : ""
        return itemDetail ? `${code} (${itemDetail})` : code
      })
      .join("; ")
  }
  return "The request was refused."
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const session = await supabase.auth.getSession()
  const token = session.data.session?.access_token
  if (!token) throw new ApiError("Sign in again to load operational records.")
  const headers = new Headers(init.headers)
  headers.set("Authorization", `Bearer ${token}`)
  if (init.body) headers.set("Content-Type", "application/json")
  const response = await fetch(`${apiBaseUrl.replace(/\/$/, "")}${path}`, { ...init, headers })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(detailOf(body))
  }
  return (await response.json()) as T
}
