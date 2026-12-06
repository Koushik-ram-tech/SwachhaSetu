import { apiBaseUrl, supabase } from "./supabase.ts"

export class ApiError extends Error {
  status: number
  constructor(message: string, status = 0) {
    super(message)
    this.name = "ApiError"
    this.status = status
  }
}

function detailOf(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail
    if (typeof detail === "string") return detail
    if (Array.isArray(detail)) return "Please check the form and try again."
  }
  if (status === 401) return "Please sign in again."
  if (status === 403) return "You don't have access to that."
  if (status === 404) return "That item was not found."
  if (status >= 500) return "Something went wrong on our side. Please try again."
  return "That didn't work. Please try again."
}

async function authorized(path: string, init: RequestInit = {}, json = true): Promise<Response> {
  const session = await supabase.auth.getSession()
  const token = session.data.session?.access_token
  if (!token) throw new ApiError("Please sign in again.", 401)
  const headers = new Headers(init.headers)
  headers.set("Authorization", `Bearer ${token}`)
  if (json && init.body) headers.set("Content-Type", "application/json")
  try {
    return await fetch(`${apiBaseUrl.replace(/\/$/, "")}${path}`, { ...init, headers })
  } catch {
    throw new ApiError("Can't reach the server. Check your connection and try again.")
  }
}

async function handle<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(detailOf(body, response.status), response.status)
  }
  return (await response.json()) as T
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  return handle<T>(await authorized(path, init))
}

export function post<T>(path: string, body?: unknown): Promise<T> {
  return api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) })
}

export function patch<T>(path: string, body: unknown): Promise<T> {
  return api<T>(path, { method: "PATCH", body: JSON.stringify(body) })
}

export async function apiForm<T>(path: string, form: FormData): Promise<T> {
  return handle<T>(await authorized(path, { method: "POST", body: form }, false))
}

export async function apiBlob(path: string): Promise<Blob> {
  const response = await authorized(path, {}, false)
  if (!response.ok) throw new ApiError(detailOf(null, response.status), response.status)
  return response.blob()
}
