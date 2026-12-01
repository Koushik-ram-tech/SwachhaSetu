import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router-dom"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../auth/AuthContext.tsx"
import { AppRoutes } from "../App.tsx"
import { homePath } from "../auth/types.ts"
import { ThemeProvider } from "../theme/ThemeContext.tsx"

const harness = vi.hoisted(() => ({
  session: null as null | { user: { id: string; email: string } },
  signInWithPassword: vi.fn(),
}))

vi.mock("../lib/supabase.ts", () => ({
  apiBaseUrl: "http://127.0.0.1:8000",
  supabase: {
    auth: {
      onAuthStateChange: (callback: (event: string, session: typeof harness.session) => void) => {
        callback("INITIAL_SESSION", harness.session)
        return { data: { subscription: { unsubscribe: vi.fn() } } }
      },
      signInWithPassword: harness.signInWithPassword,
      signUp: vi.fn(),
      signOut: vi.fn(),
      getSession: vi.fn(),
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

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ThemeProvider>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </ThemeProvider>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  harness.session = null
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true }))
})

describe("public identity", () => {
  it("shows the name, tagline, and both notices", async () => {
    renderAt("/")
    expect(screen.getByRole("heading", { name: "Smarter collection. Cleaner communities." })).toBeInTheDocument()
    expect(screen.getAllByText("ಸ್ವಚ್ಛ ಸೇತು").length).toBeGreaterThan(0)
    expect(screen.getByText("Academic prototype")).toBeInTheDocument()
    expect(screen.getByText("Simulation notice")).toBeInTheDocument()
    expect(screen.getByText("Not built yet")).toBeInTheDocument()
    expect(screen.queryByText(/14,151/)).not.toBeInTheDocument()
    expect(await screen.findByText("The local API health check answered.")).toBeInTheDocument()
  })

  it("asks for both fields before calling sign-in", async () => {
    renderAt("/sign-in")
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }))
    expect(screen.getByRole("alert")).toHaveTextContent("Enter the email and password")
    expect(harness.signInWithPassword).not.toHaveBeenCalled()
  })
})

describe("role boundary", () => {
  it("sends a citizen away from the supervisor workspace", async () => {
    harness.session = { user: { id: "111", email: "citizen@swachhasetu.local" } }
    renderAt("/app/supervisor")
    expect(await screen.findByRole("heading", { name: "That area is outside your role" })).toBeInTheDocument()
    expect(screen.queryByText("98%")).not.toBeInTheDocument()
  })
})

describe("home path", () => {
  it("prefers the single assigned role", () => {
    expect(homePath(["citizen"])).toBe("/app/citizen")
    expect(homePath(["administrator"])).toBe("/app/administrator")
  })
})
