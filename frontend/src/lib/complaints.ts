export type ComplaintHistory = {
  from_status: string | null
  to_status: string
  reason: string | null
  citizen_visible_note: string | null
  created_at: string | null
  label: string
}

export type Complaint = {
  id: string
  reference: string
  status: string
  status_label: string
  description: string | null
  latitude: number
  longitude: number
  location_source: string
  in_research_extent: boolean
  location_verification: string
  location_note: string
  context_ward_id: string | null
  assigned_ward_id: string | null
  submitted_at: string | null
  updated_at: string | null
  citizen_visible_note: string | null
  clarification_request: string | null
  citizen_clarification: string | null
  rejection_reason: string | null
  cleanup_task_id: string | null
  has_photograph: boolean
  duplicate_prevented?: boolean
  duplicate_task_prevented?: boolean
  history?: ComplaintHistory[]
  reporter_id?: string
  supervisor_notes?: string | null
  waste_stream?: string | null
  quantity_category?: string | null
  estimated_quantity_note?: string | null
  urgency?: string | null
  severity?: string | null
  accessibility?: string | null
  duration_minutes?: number | null
  team_size?: number | null
  required_qualification?: string | null
  vehicle_category?: string | null
  requires_synchronized_arrival?: boolean | null
  safety_concerns?: string | null
  hazard_review_confirmed?: boolean
}

export type StudyArea = {
  south: number
  west: number
  north: number
  east: number
  label: string
  source: string
  note: string
  attribution: string
  pilot_ward_id: string
}

export function insideExtent(lat: number, lng: number, area: StudyArea): boolean {
  return lat >= area.south && lat <= area.north && lng >= area.west && lng <= area.east
}
