import { useEffect, useMemo, useState } from "react"
import type { ReactNode } from "react"
import type { Session } from "@supabase/supabase-js"
import { apiBaseUrl, supabase } from "../lib/supabase.ts"
import { AuthContext } from "./context.ts"
import type { AuthContextValue, AuthState } from "./context.ts"
import { isAppRole } from "./types.ts"
import type { Account } from "./types.ts"

async function loadAccount(session: Session): Promise<Account> {
  let response: Response
  try {
    response = await fetch(`${apiBaseUrl.replace(/\/$/, "")}/me`, {
      headers: { Authorization: `Bearer ${session.access_token}` },
    })
  } catch {
    throw new Error("Can't reach the server. Check your connection and try again.")
  }
  const body = (await response.json().catch(() => null)) as
    | { id: string; email: string; display_name: string; roles: string[]; ward_ids: string[]; detail?: string }
    | null
  if (!response.ok || !body) {
    throw new Error(body?.detail ?? "Your account could not be loaded.")
  }
  const roles = body.roles.filter(isAppRole)
  if (roles.length === 0) throw new Error("This account has no role.")
  return {
    id: body.id,
    email: body.email || session.user.email || "",
    displayName: body.display_name,
    roles,
    wards: [],
  }
}

function friendlyAuthError(message: string): string {
  const lower = message.toLowerCase()
  if (lower.includes("invalid login")) return "That email and password do not match an account."
  if (lower.includes("already")) return "That email is already registered."
  if (lower.includes("password")) return "The password does not meet the required rule."
  if (lower.includes("confirm")) return "Confirm the email sent to that address before signing in."
  return "The sign-in service could not complete that request."
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({
    status: "loading",
    account: null,
    error: null,
  })

  useEffect(() => {
    let active = true
    const { data } = supabase.auth.onAuthStateChange((_event, session) => {
      if (!session) {
        if (active) setState({ status: "anonymous", account: null, error: null })
        return
      }
      window.setTimeout(() => {
        if (!active) return
        loadAccount(session)
          .then((account) => {
            if (active) setState({ status: "ready", account, error: null })
          })
          .catch((error: unknown) => {
            if (!active) return
            const message = error instanceof Error ? error.message : "Your account could not be loaded."
            setState({ status: "error", account: null, error: message })
          })
      }, 0)
    })
    return () => {
      active = false
      data.subscription.unsubscribe()
    }
  }, [])

  const value = useMemo<AuthContextValue>(() => {
    return {
      ...state,
      async signIn(email: string, password: string) {
        const result = await supabase.auth.signInWithPassword({ email: email.trim(), password })
        if (result.error || !result.data.session) {
          throw new Error(friendlyAuthError(result.error?.message ?? "sign-in failed"))
        }
        let account: Account
        try {
          account = await loadAccount(result.data.session)
        } catch (error) {
          await supabase.auth.signOut()
          throw error
        }
        setState({ status: "ready", account, error: null })
        return account
      },
      async register(email: string, password: string, displayName: string) {
        const result = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: { data: { display_name: displayName.trim() } },
        })
        if (result.error) {
          throw new Error(friendlyAuthError(result.error.message))
        }
        if (result.data.session) {
          const account = await loadAccount(result.data.session)
          if (!account.roles.includes("citizen") || account.roles.length !== 1) {
            await supabase.auth.signOut()
            throw new Error("Registration could not be completed.")
          }
          setState({ status: "ready", account, error: null })
          return { status: "ready" as const, account }
        }
        const identities = result.data.user?.identities ?? []
        if (!result.data.user || identities.length === 0) {
          throw new Error("That email is already registered.")
        }
        return { status: "pending_confirmation" as const }
      },
      async signOut() {
        if (state.account?.roles.includes("driver")) {
          const { post } = await import("../lib/api.ts")
          await post("/driver/tracking", { enabled: false }).catch(() => undefined)
        }
        await supabase.auth.signOut()
        setState({ status: "anonymous", account: null, error: null })
      },
      async updateDisplayName(displayName: string) {
        if (!state.account) throw new Error("Sign in before changing your name.")
        const trimmed = displayName.trim()
        const result = await supabase
          .from("profiles")
          .update({ display_name: trimmed })
          .eq("id", state.account.id)
          .select("display_name")
          .maybeSingle()
        if (result.error || !result.data) throw new Error("The name could not be saved.")
        setState({
          status: "ready",
          account: { ...state.account, displayName: result.data.display_name },
          error: null,
        })
      },
      async refresh() {
        const sessionResult = await supabase.auth.getSession()
        if (!sessionResult.data.session) {
          setState({ status: "anonymous", account: null, error: null })
          return
        }
        const account = await loadAccount(sessionResult.data.session)
        setState({ status: "ready", account, error: null })
      },
    }
  }, [state])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
