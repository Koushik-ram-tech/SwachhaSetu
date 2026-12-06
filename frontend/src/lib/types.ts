export type Person = { id: string; name: string; phone: string | null }

export type Vehicle = {
  id: string
  registration: string
  vehicle_type: string
  type_label: string
  status: "available" | "under_repair" | "retired"
  driver_id: string | null
  driver_name: string | null
  notes: string | null
  open_issues: number
  waste_streams?: string[]
  capacity_note?: string | null
  helper_id?: string | null
  helper_name?: string | null
  home_ward_id?: string | null
  home_ward_name?: string | null
  service_provider_id?: string | null
  provider_name?: string | null
  corporation?: string | null
  record_class?: RecordClass
  tracking?: "not_sharing" | "waiting" | "live" | "stale" | "offline"
}

export type Report = {
  id: string
  reference: string
  status: string
  status_title: string
  status_label: string
  description: string | null
  latitude: number
  longitude: number
  submitted_at: string | null
  updated_at: string | null
  citizen_visible_note: string | null
  clarification_request: string | null
  citizen_clarification: string | null
  rejection_reason: string | null
  cleanup_task_id: string | null
  duplicate_of: string | null
  waste_stream: string | null
  quantity_category: string | null
  location_match?: string | null
  ward_label?: string | null
  corporation_label?: string | null
  has_duplicate_candidates?: boolean
  history?: { to_status: string; label: string; created_at: string | null; citizen_visible_note: string | null }[]
}

export type Job = {
  id: string
  complaint_id: string
  reference: string
  latitude: number
  longitude: number
  description: string | null
  instructions: string | null
  scheduled_for: string
  status: "assigned" | "in_progress" | "awaiting_review" | "needs_reassignment" | "completed" | "cancelled"
  status_label: string
  pickup_status: "not_needed" | "pending" | "collected"
  waste_stream?: string | null
  quantity?: string | null
  needs_transport?: boolean
  window?: string | null
  worker_ready?: boolean
  driver_ready?: boolean
  unloaded?: boolean
  unloading?: { facility: string | null; note: string | null; stream: string | null; driver: string | null; verification: "verified" | "pending" | "rejected"; at: string | null } | null
  worker: Person | null
  driver: Person | null
  helper?: Person | null
  vehicle: { id: string; registration: string; type_label: string; status: string } | null
  worker_note: string | null
  review_note: string | null
  has_after_photo: boolean
  created_at: string | null
  started_at: string | null
  submitted_at: string | null
  collected_at: string | null
  completed_at: string | null
}

export type StaffMember = {
  id: string
  display_name: string
  phone: string | null
  on_duty: boolean
  role: "worker" | "driver"
  open_jobs: number
  vehicle: string | null
  designation?: string | null
  attendance?: string
  attendance_label?: string
}

export type Overview = {
  new_reports: number
  waiting_on_citizen: number
  jobs_open: number
  jobs_to_approve: number
  jobs_to_reassign: number
  done_today: number
  vehicle_problems: number
  jobs_on_broken_vehicles: number
  jobs_with_absent_worker: number
  workers_on_duty: number
  vehicles_available: number
}

export type SimilarReport = {
  id: string
  reference: string
  status_title: string
  description: string | null
  submitted_at: string | null
  distance_m: number
}

export type VehicleIssue = {
  id: string
  description: string
  created_at: string
  vehicle_id: string
  registration: string
  reported_by: string
}

export type PersonRecord = {
  id: string
  display_name: string
  email: string | null
  phone: string | null
  active: boolean
  on_duty: boolean
  role: "citizen" | "worker" | "driver" | "supervisor" | "administrator"
  designation?: string | null
  employment_type?: string | null
  reviews_unassigned?: boolean
  record_class?: RecordClass
  home_ward?: string | null
  corporation?: string | null
  provider_name?: string | null
  vehicles?: string | null
  supervised_wards?: number
  supervised_sample?: string | null
  created_at: string | null
}

export type RecordClass = "operational" | "demonstration" | "automated_test" | "development"

export type FeedbackState = {
  can_answer: boolean
  can_reopen: boolean
  answer: "clean" | "still_dirty" | null
  reopened: number
  reopen_in_progress: boolean
}

export type Suggestion = {
  worker: { id: string; name: string; reason: string } | null
  needs_vehicle: boolean
  vehicle_reason: string
  vehicle: {
    vehicle_id: string
    registration: string
    vehicle_type: string
    driver_id: string
    driver_name: string
    helper_id: string | null
    helper_name: string | null
    helper_borrowed: boolean
    reason: string
  } | null
  window: string | null
  window_start: string | null
  window_note: string | null
  notes: string[]
}

export type PublicMap = {
  days: number
  cell_m: number
  cells: { lat: number; lng: number; cleaned: number; in_progress: number; waiting: number }[]
  totals: { cleaned: number; in_progress: number; waiting: number; confirmed_clean: number }
}
