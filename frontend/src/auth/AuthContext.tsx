import { useEffect, useMemo, useState } from "react"
import type { ReactNode } from "react"
import type { Session } from "@supabase/supabase-js"
import { supabase } from "../lib/supabase.ts"
import { AuthContext } from "./context.ts"
import type { AuthContextValue, AuthState } from "./context.ts"
import { isAppRole } from "./types.ts"
import type { Account, WardRef } from "./types.ts"

function namesOf(value: unknown): string[] {
  if (Array.isArray(value)) return value.flatMap(namesOf)
  if (value && typeof value === "object" && "name" in value) {
    const name = value.name
    return typeof name === "string" ? [name] : []
  }
  return []
}

function wardsOf(value: unknown): WardRef[] {
  const rows = Array.isArray(value) ? value : value ? [value] : []
  return rows.flatMap((row) => {
    if (!row || typeof row !== "object" || !("id" in row) || !("name" in row)) return []
    const id = row.id
    const name = row.name
    if (typeof id !== "string" || typeof name !== "string") return []
    return [{ id, name }]
  })
}

async function loadAccount(session: Session): Promise<Account> {
  const userId = session.user.id
  const [profileResult, roleResult, wardResult] = await Promise.all([
    supabase.from("profiles").select("display_name").eq("id", userId).maybeSingle(),
    supabase.from("user_roles").select("roles(name)").eq("user_id", userId),
    supabase.from("user_ward_assignments").select("wards(id, name)").eq("user_id", userId),
  ])
  if (profileResult.error || roleResult.error || wardResult.error || !profileResult.data) {
    throw new Error("Your account could not be loaded.")
  }
  const roles = (roleResult.data ?? []).flatMap((row) => namesOf(row.roles)).filter(isAppRole)
  if (roles.length === 0) throw new Error("Your account has no role.")
  const wards = (wardResult.data ?? []).flatMap((row) => wardsOf(row.wards))
  return {
    id: userId,
    email: session.user.email ?? "",
    displayName: profileResult.data.display_name,
    roles,
    wards,
  }
}

function friendlyAuthError(message: string): string {
  const lower = message.toLowerCase()
  if (lower.includes("invalid login")) return "That email and password do not match a local account."
  if (lower.includes("already")) return "That email is already registered."
  if (lower.includes("password")) return "The password does not meet the local rule."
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
        const account = await loadAccount(result.data.session)
        setState({ status: "ready", account, error: null })
        return account
      },
      async register(email: string, password: string, displayName: string) {
        const result = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: { data: { display_name: displayName.trim() } },
        })
        if (result.error || !result.data.session) {
          throw new Error(friendlyAuthError(result.error?.message ?? "registration failed"))
        }
        const account = await loadAccount(result.data.session)
        if (!account.roles.includes("citizen") || account.roles.length !== 1) {
          await supabase.auth.signOut()
          throw new Error("Registration could not be completed as a citizen account.")
        }
        setState({ status: "ready", account, error: null })
        return account
      },
      async signOut() {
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
