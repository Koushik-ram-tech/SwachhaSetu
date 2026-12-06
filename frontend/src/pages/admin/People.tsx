import { useState } from "react"
import { useSearchParams } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { patch, post } from "../../lib/api.ts"
import type { PersonRecord } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { CLASS_BADGE, DESIGNATIONS, EMPLOYMENT, designationLabel, isTestClass, type Ward } from "../../lib/ops.ts"
import { WardPicker } from "../../ui/WardPicker.tsx"
import { Badge, Empty, ErrorNote, Field, Loading, Modal, Page, Tabs } from "../../ui/ui.tsx"

type Role = PersonRecord["role"]
type Filter = Role | "all" | "staff"
type View = "active" | "deactivated" | "test"
const ROLE_LABEL: Record<Role, string> = {
  citizen: "Citizen",
  worker: "Worker",
  driver: "Driver",
  supervisor: "Supervisor",
  administrator: "Administrator",
}

export function AdminPeople() {
  const auth = useAuth()
  const [params, setParams] = useSearchParams()
  const filter = (params.get("role") as Filter) || "staff"
  const view = (params.get("view") as View) || "active"
  const people = useApi<PersonRecord[]>("/people")
  const [query, setQuery] = useState("")
  const [editing, setEditing] = useState<PersonRecord | null>(null)
  const adding = params.get("add") === "1"

  // Test accounts (automated suites and the local seed sign-ins) are hidden unless "Test" is chosen. Nothing is deleted.
  const inView = (person: PersonRecord) =>
    view === "test" ? isTestClass(person.record_class) : !isTestClass(person.record_class) && person.active === (view === "active")
  const visible = (people.data ?? []).filter(inView)
  const list = visible.filter(
    (person) =>
      (filter === "all" || (filter === "staff" ? person.role !== "citizen" : person.role === filter)) &&
      (!query.trim() ||
        `${person.display_name} ${person.email ?? ""} ${person.phone ?? ""} ${person.home_ward ?? ""} ${person.vehicles ?? ""}`.toLowerCase().includes(query.trim().toLowerCase())),
  )
  const count = (role: Role) => visible.filter((person) => person.role === role).length
  const viewCount = (value: View) =>
    (people.data ?? []).filter((person) => (value === "test" ? isTestClass(person.record_class) : !isTestClass(person.record_class) && person.active === (value === "active"))).length

  function setParam(key: string, value: string | null) {
    const next = new URLSearchParams(params)
    if (value === null) next.delete(key)
    else next.set(key, value)
    setParams(next, { replace: true })
  }

  return (
    <Page title="People" subtitle="Create staff accounts and manage roles." actions={<button type="button" className="btn btn-primary" onClick={() => setParam("add", "1")}>+ Add staff member</button>}>
      <Tabs
        value={view}
        onChange={(value) => setParam("view", value === "active" ? null : value)}
        options={[
          { value: "active", label: "Active", count: viewCount("active") },
          { value: "deactivated", label: "Deactivated", count: viewCount("deactivated") },
          { value: "test", label: "Test", count: viewCount("test") },
        ]}
      />
      {view === "test" ? (
        <p className="text-sm text-muted">Accounts made by the automated tests, and the local sign-in accounts from the seed file. Kept for the record, never used in operations views.</p>
      ) : null}
      <Tabs
        value={filter}
        onChange={(value) => setParam("role", value === "staff" ? null : value)}
        options={[
          { value: "staff", label: "Staff", count: visible.filter((person) => person.role !== "citizen").length },
          { value: "supervisor", label: "Supervisors", count: count("supervisor") },
          { value: "worker", label: "Workers", count: count("worker") },
          { value: "driver", label: "Drivers", count: count("driver") },
          { value: "citizen", label: "Citizens", count: count("citizen") },
          { value: "administrator", label: "Admins", count: count("administrator") },
          { value: "all", label: "Everyone" },
        ]}
      />
      <input className="input" placeholder="Search by name, email, phone, ward or vehicle" value={query} onChange={(event) => setQuery(event.target.value)} />
      {people.loading && !people.data ? <Loading /> : null}
      {people.error ? <ErrorNote message={people.error} onRetry={people.reload} /> : null}
      {people.data && list.length === 0 ? <Empty title="No one here" /> : null}
      <div className="card divide-y divide-line">
        {list.map((person) => (
          <button key={person.id} type="button" className="flex w-full items-center justify-between gap-3 p-4 text-left hover:bg-soft transition-colors" onClick={() => setEditing(person)}>
            <div className="grid min-w-0 gap-0.5">
              <span className="truncate font-bold">
                {person.display_name}
                {person.id === auth.account?.id ? <span className="ml-1 text-sm font-semibold text-muted">(you)</span> : null}
              </span>
              <span className="truncate text-sm text-muted">
                {person.email}
                {person.phone ? ` · ${person.phone}` : ""}
              </span>
              <PersonFacts person={person} />
            </div>
            <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
              {CLASS_BADGE[person.record_class ?? ""] ? <Badge tone={CLASS_BADGE[person.record_class ?? ""]!.tone}>{CLASS_BADGE[person.record_class ?? ""]!.label}</Badge> : null}
              {!person.active ? <Badge tone="bad">Deactivated</Badge> : null}
              <Badge tone={person.role === "citizen" ? "plain" : "info"}>{ROLE_LABEL[person.role]}</Badge>
            </div>
          </button>
        ))}
      </div>

      {adding ? (
        <AddPerson
          onClose={() => setParam("add", null)}
          onDone={(person) => {
            people.setData([person, ...(people.data ?? [])])
            people.reload()
            setParam("add", null)
          }}
        />
      ) : null}
      {editing ? (
        <EditPerson
          person={editing}
          self={editing.id === auth.account?.id}
          onClose={() => setEditing(null)}
          onDone={() => {
            people.reload()
            setEditing(null)
          }}
        />
      ) : null}
    </Page>
  )
}

function PersonFacts({ person }: { person: PersonRecord }) {
  const facts = [
    designationLabel(person.designation),
    person.home_ward ? `${person.home_ward}${person.corporation ? ` (${person.corporation.replace("Bengaluru ", "").replace(" City Corporation", "")})` : ""}` : null,
    person.supervised_wards ? `Supervises ${person.supervised_wards === 1 ? person.supervised_sample : `${person.supervised_wards} wards`}` : null,
    person.provider_name,
    person.vehicles ? `Vehicle ${person.vehicles}` : null,
  ].filter(Boolean)
  return facts.length ? <span className="truncate text-xs text-muted">{facts.join(" · ")}</span> : null
}

function AddPerson({ onClose, onDone }: { onClose: () => void; onDone: (person: PersonRecord) => void }) {
  const [form, setForm] = useState({ display_name: "", email: "", phone: "", role: "worker" as Exclude<Role, "citizen">, password: "" })
  const [details, setDetails] = useState({ designation: "", employment_type: "", service_provider_id: "", reviews_unassigned: false })
  const [home, setHome] = useState<Ward[]>([])
  const [wards, setWards] = useState<Ward[]>([])
  const providers = useApi<{ id: string; name: string; active: boolean }[]>("/service-providers")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const staff = form.role === "worker" || form.role === "driver"
  const designations = Object.entries(DESIGNATIONS).filter(([, item]) => item.role === form.role)

  async function save() {
    if (form.display_name.trim().length < 2) return setError("Enter the person's name.")
    if (!/^\S+@\S+\.\S+$/.test(form.email.trim())) return setError("Enter a valid email.")
    if (form.password.length < 8) return setError("The password needs at least 8 characters.")
    setBusy(true)
    setError(null)
    try {
      const person = await post<PersonRecord>("/people", { ...form, phone: form.phone.trim() || null })
      if (staff || form.role === "supervisor") {
        await patch(`/people/${person.id}/assignment`, {
          designation: details.designation || null,
          employment_type: staff ? details.employment_type || null : null,
          service_provider_id: staff ? details.service_provider_id || null : null,
          home_ward_id: (form.role === "supervisor" ? wards[0] : home[0])?.id ?? null,
          ...(form.role === "supervisor" ? { ward_ids: wards.map((ward) => ward.id), reviews_unassigned: details.reviews_unassigned } : {}),
        })
      }
      onDone({ ...person, designation: details.designation || null, home_ward: (home[0] ?? wards[0])?.name ?? null, supervised_wards: wards.length })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not create the account.")
      setBusy(false)
    }
  }

  return (
    <Modal title="Add staff member" onClose={onClose}>
      <div className="grid gap-4">
        <Field label="Role">
          <select className="input" value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value as typeof form.role })}>
            <option value="worker">Worker (cleans spots)</option>
            <option value="driver">Driver (collects with a vehicle)</option>
            <option value="supervisor">Supervisor (reviews and assigns)</option>
            <option value="administrator">Administrator</option>
          </select>
        </Field>
        <Field label="Full name">
          <input className="input" value={form.display_name} onChange={(event) => setForm({ ...form, display_name: event.target.value })} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Email (used to sign in)">
            <input className="input" type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} />
          </Field>
          <Field label="Phone" hint="Optional.">
            <input className="input" type="tel" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} />
          </Field>
        </div>
        <Field label="Temporary password" hint="Share it with the person. They can sign in right away.">
          <input className="input" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} />
        </Field>
        {designations.length ? (
          <Field label="Job">
            <select className="input" value={details.designation} onChange={(event) => setDetails({ ...details, designation: event.target.value })}>
              <option value="">Not set</option>
              {designations.map(([value, item]) => (
                <option key={value} value={value}>
                  {item.label}
                </option>
              ))}
            </select>
          </Field>
        ) : null}
        {staff ? (
          <>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Employment">
                <select className="input" value={details.employment_type} onChange={(event) => setDetails({ ...details, employment_type: event.target.value })}>
                  <option value="">Not set</option>
                  {EMPLOYMENT.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Contractor or operator">
                <select className="input" value={details.service_provider_id} onChange={(event) => setDetails({ ...details, service_provider_id: event.target.value })}>
                  <option value="">None</option>
                  {(providers.data ?? []).filter((item) => item.active).map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
            <WardPicker label="Home ward" value={home} onChange={(next) => setHome(next.slice(-1))} />
          </>
        ) : null}
        {form.role === "supervisor" ? (
          <>
            <WardPicker label="Wards this supervisor manages" multiple value={wards} onChange={setWards} />
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input type="checkbox" checked={details.reviews_unassigned} onChange={(event) => setDetails({ ...details, reviews_unassigned: event.target.checked })} />
              Also reviews reports that could not be placed in a ward
            </label>
          </>
        ) : null}
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className="btn btn-primary btn-big" onClick={() => void save()} disabled={busy}>
          {busy ? "Creating…" : "Create account"}
        </button>
      </div>
    </Modal>
  )
}

type Assignment = {
  designation?: string | null
  employment_type?: string | null
  service_provider_id?: string | null
  home_ward_id?: string | null
  home_ward_name?: string | null
  wards: Ward[]
  reviews_unassigned: boolean
}

function EditPerson({ person, self, onClose, onDone }: { person: PersonRecord; self: boolean; onClose: () => void; onDone: (person: PersonRecord) => void }) {
  const [role, setRole] = useState<Role>(person.role)
  const [name, setName] = useState(person.display_name)
  const [phone, setPhone] = useState(person.phone ?? "")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const current = useApi<Assignment>(`/people/${person.id}/assignment`)
  const providers = useApi<{ id: string; name: string }[]>("/service-providers")
  const [edits, setEdits] = useState<Partial<Assignment> & { home?: Ward[] }>({})
  const merged: Assignment = { wards: [], reviews_unassigned: false, ...current.data, ...edits }
  const home: Ward[] =
    edits.home ?? (current.data?.home_ward_id ? [{ id: current.data.home_ward_id, name: current.data.home_ward_name ?? "Home ward", ward_no: null, corporation: null }] : [])
  const staff = role === "worker" || role === "driver"
  const designations = Object.entries(DESIGNATIONS).filter(([, item]) => item.role === role)

  async function save(extra: Partial<{ active: boolean }> = {}) {
    setBusy(true)
    setError(null)
    try {
      const saved = await patch<PersonRecord>(`/people/${person.id}`, { role, display_name: name.trim(), phone: phone.trim(), ...extra })
      if (role === "supervisor" || staff) {
        await patch(`/people/${person.id}/assignment`, {
          designation: merged.designation || null,
          employment_type: staff ? merged.employment_type || null : null,
          service_provider_id: staff ? merged.service_provider_id || null : null,
          home_ward_id: home[0]?.id ?? null,
          ...(role === "supervisor" ? { ward_ids: merged.wards.map((ward) => ward.id), reviews_unassigned: merged.reviews_unassigned } : {}),
        })
      }
      onDone({ ...saved, designation: merged.designation || null })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save.")
      setBusy(false)
    }
  }

  return (
    <Modal title={person.display_name} onClose={onClose}>
      <div className="grid gap-4">
        <p className="text-sm text-muted">{person.email}</p>
        <Field label="Name">
          <input className="input" value={name} onChange={(event) => setName(event.target.value)} />
        </Field>
        <Field label="Phone">
          <input className="input" type="tel" value={phone} onChange={(event) => setPhone(event.target.value)} />
        </Field>
        <Field label="Role">
          <select className="input" value={role} disabled={self} onChange={(event) => setRole(event.target.value as Role)}>
            {Object.entries(ROLE_LABEL).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        {designations.length ? (
          <Field label="Job">
            <select className="input" value={merged.designation ?? ""} onChange={(event) => setEdits({ ...edits, designation: event.target.value })}>
              <option value="">Not set</option>
              {designations.map(([value, item]) => (
                <option key={value} value={value}>
                  {item.label}
                </option>
              ))}
            </select>
          </Field>
        ) : null}
        {staff ? (
          <>
            <Field label="Employment">
              <select className="input" value={merged.employment_type ?? ""} onChange={(event) => setEdits({ ...edits, employment_type: event.target.value })}>
                <option value="">Not set</option>
                {EMPLOYMENT.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Contractor or operator" hint={providers.data?.length ? undefined : "Add contractors under Areas."}>
              <select className="input" value={merged.service_provider_id ?? ""} onChange={(event) => setEdits({ ...edits, service_provider_id: event.target.value })}>
                <option value="">None</option>
                {(providers.data ?? []).map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </Field>
            <WardPicker label="Home ward" value={home} onChange={(wards) => setEdits({ ...edits, home: wards.slice(-1) })} />
          </>
        ) : null}
        {role === "supervisor" ? (
          <>
            <WardPicker label="Wards this supervisor manages" multiple value={merged.wards} onChange={(wards) => setEdits({ ...edits, wards })} />
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input type="checkbox" checked={merged.reviews_unassigned} onChange={(event) => setEdits({ ...edits, reviews_unassigned: event.target.checked })} />
              Also reviews reports that could not be placed in a ward
            </label>
          </>
        ) : null}
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className="btn btn-primary btn-big" onClick={() => void save()} disabled={busy}>
          Save
        </button>
        {self ? null : person.active ? (
          <button type="button" className="btn btn-danger" onClick={() => void save({ active: false })} disabled={busy}>
            Deactivate account
          </button>
        ) : (
          <button type="button" className="btn btn-outline" onClick={() => void save({ active: true })} disabled={busy}>
            Reactivate account
          </button>
        )}
      </div>
    </Modal>
  )
}
