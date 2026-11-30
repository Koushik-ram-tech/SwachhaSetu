export const roles = ["citizen", "supervisor", "worker", "driver", "administrator"] as const

export type AppRole = (typeof roles)[number]

export type WardRef = {
  id: string
  name: string
}

export type Account = {
  id: string
  email: string
  displayName: string
  roles: AppRole[]
  wards: WardRef[]
}

export function isAppRole(value: string): value is AppRole {
  return roles.some((role) => role === value)
}

export function homePath(accountRoles: readonly AppRole[]): string {
  const preferred: AppRole[] = ["administrator", "supervisor", "worker", "driver", "citizen"]
  const role = preferred.find((candidate) => accountRoles.includes(candidate)) ?? "citizen"
  return `/app/${role}`
}

export function roleLabel(role: AppRole): string {
  if (role === "administrator") return "Administrator"
  return role.charAt(0).toUpperCase() + role.slice(1)
}
