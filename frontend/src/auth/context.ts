import { createContext } from "react"
import type { Account } from "./types.ts"

export type AuthStatus = "loading" | "anonymous" | "ready" | "error"

export type AuthState = {
  status: AuthStatus
  account: Account | null
  error: string | null
}

export type RegisterResult =
  | { status: "ready"; account: Account }
  | { status: "pending_confirmation" }

export type AuthContextValue = AuthState & {
  signIn: (email: string, password: string) => Promise<Account>
  register: (email: string, password: string, displayName: string) => Promise<RegisterResult>
  signOut: () => Promise<void>
  updateDisplayName: (displayName: string) => Promise<void>
  refresh: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
