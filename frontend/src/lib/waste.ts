/** Citizen-facing waste types. Codes match public.waste_streams. */
export const WASTE_TYPES = [
  { code: "uncertain", label: "Mixed garbage", hint: "Not sure, or a mix", icon: "🗑️" },
  { code: "wet", label: "Food or garden", hint: "Wet, rots quickly", icon: "🥬" },
  { code: "dry", label: "Plastic, paper, cloth", hint: "Dry waste", icon: "🧴" },
  { code: "construction_demolition", label: "Construction debris", hint: "Bricks, rubble, tiles", icon: "🧱" },
  { code: "sanitary", label: "Sanitary waste", hint: "Diapers, pads", icon: "🧻" },
  { code: "special_care", label: "Possibly hazardous", hint: "Batteries, bulbs, chemicals, medicines", icon: "⚠️" },
] as const

export const SIZES = [
  { code: "small", label: "Small", hint: "Fits in a bag or two" },
  { code: "medium", label: "Medium", hint: "A pile, about a cart load" },
  { code: "large", label: "Large", hint: "Needs a vehicle" },
] as const

export function wasteLabel(code: string | null | undefined): string | null {
  return WASTE_TYPES.find((type) => type.code === code)?.label ?? null
}

export function sizeLabel(code: string | null | undefined): string | null {
  return SIZES.find((size) => size.code === code)?.label ?? null
}

/** "2 days", "5 hours": how long a report has been waiting. */
export function waitingFor(iso: string | null | undefined): string | null {
  if (!iso) return null
  const hours = (Date.now() - new Date(iso).getTime()) / 3_600_000
  if (hours < 1) return "under an hour"
  if (hours < 24) return `${Math.floor(hours)} hour${Math.floor(hours) === 1 ? "" : "s"}`
  const days = Math.floor(hours / 24)
  return `${days} day${days === 1 ? "" : "s"}`
}
