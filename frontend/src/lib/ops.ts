/** Plain-language labels for Bengaluru operations (D44). */

export const STREAMS = [
  { value: "wet", label: "Wet" },
  { value: "dry", label: "Dry" },
  { value: "sanitary", label: "Sanitary" },
  { value: "special_care", label: "Special care" },
  { value: "construction_demolition", label: "Construction debris" },
] as const

export const DESIGNATIONS: Record<string, { label: string; role: "worker" | "driver" | "supervisor" }> = {
  pourakarmika: { label: "Pourakarmika (street sweeping)", role: "worker" },
  collection_helper: { label: "Collection helper", role: "worker" },
  auto_tipper_driver: { label: "Auto-tipper driver", role: "driver" },
  compactor_driver: { label: "Compactor driver", role: "driver" },
  tractor_driver: { label: "Tractor driver", role: "driver" },
  ward_inspector: { label: "Ward health / sanitary inspector", role: "supervisor" },
  pourakarmika_supervisor: { label: "Pourakarmika supervisor", role: "supervisor" },
}

export const EMPLOYMENT = [
  { value: "permanent", label: "Permanent" },
  { value: "direct_payment", label: "Direct payment" },
  { value: "contract", label: "Contract (through a contractor)" },
]

export const FACILITY_TYPES = [
  { value: "transfer", label: "Transfer point" },
  { value: "dwcc", label: "Dry waste collection centre" },
  { value: "plant", label: "Processing plant" },
  { value: "cd_plant", label: "Construction debris site" },
  { value: "landfill", label: "Landfill" },
  { value: "other", label: "Other" },
]

export const DUTY_KINDS = [
  { value: "sweeping", label: "Street sweeping", role: "worker" },
  { value: "collection", label: "Door-to-door collection", role: "driver" },
  { value: "transfer", label: "Transfer to facility", role: "driver" },
] as const

export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

export function streamLabel(value: string | null | undefined): string {
  if (value === "uncertain" || value === "mixed") return "Mixed wet and dry"
  return STREAMS.find((item) => item.value === value)?.label ?? "Type not confirmed"
}

const SIZES: Record<string, string> = { small: "Small pile", medium: "Medium pile", large: "Large pile" }

export function pileLabel(value: string | null | undefined): string {
  return (value && SIZES[value]) || "Size not given"
}

export const ATTENDANCE_LABEL: Record<string, string> = {
  on_duty: "On duty",
  ended: "Ended duty",
  off_duty: "Off duty",
  not_due: "Not yet due",
  late: "Late",
  absent: "Absent",
  not_checked_in: "Not checked in",
}

export type Ward = { id: string; ward_no: string | null; name: string; corporation: string | null }

export function wardText(ward: Pick<Ward, "ward_no" | "name" | "corporation">): string {
  const corp = ward.corporation?.replace("Bengaluru ", "").replace(" City Corporation", "")
  return `${ward.ward_no ? `Ward ${ward.ward_no} · ` : ""}${ward.name}${corp ? ` (${corp})` : ""}`
}

export type Facility = {
  id: string
  name: string
  facility_type: string
  streams: string[]
  latitude: number | null
  longitude: number | null
  verification: string
  record_class: string
}

/** How a record is labelled across the administrator pages (D45). */
export const CLASS_BADGE: Record<string, { label: string; tone: "good" | "warn" | "info" | "plain" } | undefined> = {
  operational: undefined,
  demonstration: { label: "Demo", tone: "info" },
  automated_test: { label: "Automated test", tone: "plain" },
  development: { label: "Local test account", tone: "plain" },
  historical_reference: { label: "Historical reference", tone: "plain" },
  community_reference: { label: "Community-mapped (OSM)", tone: "warn" },
}

export function isTestClass(value: string | null | undefined): boolean {
  return value === "automated_test" || value === "development"
}

export function designationLabel(value: string | null | undefined): string | null {
  return value ? (DESIGNATIONS[value]?.label ?? value.replace(/_/g, " ")) : null
}
