import type { AppRole } from "./auth/types.ts"

export type NavItem = {
  label: string
  to: string
  planned: boolean
}

export const navigation: Record<AppRole, NavItem[]> = {
  citizen: [
    { label: "Overview", to: "/app/citizen", planned: false },
    { label: "Report waste", to: "/app/citizen/report", planned: false },
    { label: "My complaints", to: "/app/citizen/complaints", planned: false },
    { label: "Profile", to: "/app/citizen/profile", planned: false },
  ],
  supervisor: [
    { label: "Overview", to: "/app/supervisor", planned: false },
    { label: "Workforce", to: "/app/supervisor/workforce", planned: false },
    { label: "Fleet", to: "/app/supervisor/fleet", planned: false },
    { label: "Collection tasks", to: "/app/supervisor/tasks", planned: false },
    { label: "Collection blocks", to: "/app/supervisor/blocks", planned: false },
    { label: "Provenance", to: "/app/supervisor/provenance", planned: false },
    { label: "Complaints", to: "/app/supervisor/complaints", planned: false },
    { label: "Route planner", to: "/app/supervisor/planner", planned: false },
    { label: "Disruption recovery", to: "/app/supervisor/recovery", planned: true },
    { label: "Facilities", to: "/app/supervisor/facilities", planned: false },
    { label: "Analytics", to: "/app/supervisor/analytics", planned: true },
    { label: "Profile", to: "/app/supervisor/profile", planned: false },
  ],
  worker: [
    { label: "Overview", to: "/app/worker", planned: false },
    { label: "Assigned tasks", to: "/app/worker/tasks", planned: true },
    { label: "Report issue", to: "/app/worker/issue", planned: true },
    { label: "Cleanup evidence", to: "/app/worker/evidence", planned: true },
    { label: "Profile", to: "/app/worker/profile", planned: false },
  ],
  driver: [
    { label: "Overview", to: "/app/driver", planned: false },
    { label: "Assigned vehicle", to: "/app/driver/vehicle", planned: true },
    { label: "Collection routes", to: "/app/driver/routes", planned: true },
    { label: "Report breakdown", to: "/app/driver/breakdown", planned: true },
    { label: "Profile", to: "/app/driver/profile", planned: false },
  ],
  administrator: [
    { label: "Overview", to: "/app/administrator", planned: false },
    { label: "User management", to: "/app/administrator/users", planned: true },
    { label: "Dataset management", to: "/app/administrator/datasets", planned: false },
    { label: "Configuration", to: "/app/administrator/configuration", planned: false },
    { label: "Provenance", to: "/app/administrator/provenance", planned: false },
    { label: "Research experiments", to: "/app/administrator/experiments", planned: true },
    { label: "Audit logs", to: "/app/administrator/audit", planned: true },
    { label: "Profile", to: "/app/administrator/profile", planned: false },
  ],
}
