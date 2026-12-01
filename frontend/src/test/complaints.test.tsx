import { render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../auth/AuthContext.tsx"
import { AppRoutes } from "../App.tsx"
import { ThemeProvider } from "../theme/ThemeContext.tsx"

const harness = vi.hoisted(() => ({
  session: {
    access_token: "test-token",
    user: { id: "11111111-1111-4111-8111-111111111111", email: "citizen@swachhasetu.local" },
  } as {
    access_token: string
    user: { id: string; email: string }
  } | null,
}))

vi.mock("../lib/supabase.ts", () => ({
  apiBaseUrl: "http://127.0.0.1:8000",
  supabase: {
    auth: {
      onAuthStateChange: (callback: (event: string, session: typeof harness.session) => void) => {
        callback("INITIAL_SESSION", harness.session)
        return { data: { subscription: { unsubscribe: vi.fn() } } }
      },
      signInWithPassword: vi.fn(),
      signUp: vi.fn(),
      signOut: vi.fn(),
      getSession: vi.fn(async () => ({ data: { session: harness.session } })),
    },
    from: (table: string) => {
      const payload =
        table === "profiles"
          ? { data: { display_name: "Dev Citizen" }, error: null }
          : table === "user_roles"
            ? { data: [{ roles: { name: "citizen" } }], error: null }
            : { data: [{ wards: { id: "ward-1", name: "Ejipura" } }], error: null }
      const promise = Promise.resolve(payload)
      const builder = {
        select: () => builder,
        eq: () => builder,
        update: () => builder,
        maybeSingle: () => promise,
        then: promise.then.bind(promise),
      }
      return builder
    },
  },
}))

describe("citizen report form", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo) => {
        const url = String(input)
        if (url.includes("/complaints/study-area")) {
          return {
            ok: true,
            json: async () => ({
              south: 12.935245,
              west: 77.6174776,
              north: 12.955245,
              east: 77.6374776,
              label: "Ejipura",
              source: "nominatim",
              note: "Approximate research extent.",
              attribution: "Map tiles © OpenStreetMap contributors.",
              pilot_ward_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
            }),
          }
        }
        if (url.endsWith("/complaints")) {
          return { ok: true, json: async () => [] }
        }
        return { ok: true, json: async () => ({}) }
      }),
    )
  })

  it("shows a working report form instead of the planned preview", async () => {
    render(
      <MemoryRouter initialEntries={["/app/citizen/report"]}>
        <ThemeProvider>
          <AuthProvider>
            <AppRoutes />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByRole("heading", { name: "Report waste" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Submit report" })).toBeEnabled()
    expect(screen.queryByText("This form is a layout preview")).not.toBeInTheDocument()
  })

  it("shows an empty complaints list from stored records", async () => {
    render(
      <MemoryRouter initialEntries={["/app/citizen/complaints"]}>
        <ThemeProvider>
          <AuthProvider>
            <AppRoutes />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText("No reports are stored for this account.")).toBeInTheDocument()
  })
})
