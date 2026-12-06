import { useState } from "react"
import { useSearchParams } from "react-router-dom"
import { useAuth } from "../../auth/useAuth.ts"
import { patch, post } from "../../lib/api.ts"
import type { PersonRecord } from "../../lib/types.ts"
import { useApi } from "../../lib/useApi.ts"
import { Badge, Empty, ErrorNote, Field, Loading, Modal, Page, Tabs } from "../../ui/ui.tsx"

type Role = PersonRecord["role"]
type Filter = Role | "all" | "staff"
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
  const people = useApi<PersonRecord[]>("/people")
  const [query, setQuery] = useState("")
  const [editing, setEditing] = useState<PersonRecord | null>(null)
  const adding = params.get("add") === "1"

  const list = (people.data ?? []).filter(
    (person) =>
      (filter === "all" || (filter === "staff" ? person.role !== "citizen" : person.role === filter)) &&
      (!query.trim() || `${person.display_name} ${person.email ?? ""} ${person.phone ?? ""}`.toLowerCase().includes(query.trim().toLowerCase())),
  )
  const count = (role: Role) => (people.data ?? []).filter((person) => person.role === role).length

  function setParam(key: string, value: string | null) {
    const next = new URLSearchParams(params)
    if (value === null) next.delete(key)
    else next.set(key, value)
    setParams(next, { replace: true })
  }

  return (
    <Page title="People" subtitle="Create staff accounts and manage roles." actions={<button type="button" className="btn btn-primary" onClick={() => setParam("add", "1")}>+ Add staff member</button>}>
      <Tabs
        value={filter}
        onChange={(value) => setParam("role", value === "staff" ? null : value)}
        options={[
          { value: "staff", label: "Staff", count: (people.data ?? []).filter((person) => person.role !== "citizen").length },
          { value: "supervisor", label: "Supervisors", count: count("supervisor") },
          { value: "worker", label: "Workers", count: count("worker") },
          { value: "driver", label: "Drivers", count: count("driver") },
          { value: "citizen", label: "Citizens", count: count("citizen") },
          { value: "administrator", label: "Admins", count: count("administrator") },
          { value: "all", label: "Everyone" },
        ]}
      />
      <input className="input" placeholder="Search by name, email or phone" value={query} onChange={(event) => setQuery(event.target.value)} />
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
            </div>
            <div className="flex shrink-0 items-center gap-2">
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
            setParam("add", null)
          }}
        />
      ) : null}
      {editing ? (
        <EditPerson
          person={editing}
          self={editing.id === auth.account?.id}
          onClose={() => setEditing(null)}
          onDone={(person) => {
            people.setData((people.data ?? []).map((item) => (item.id === person.id ? person : item)))
            setEditing(null)
          }}
        />
      ) : null}
    </Page>
  )
}

function AddPerson({ onClose, onDone }: { onClose: () => void; onDone: (person: PersonRecord) => void }) {
  const [form, setForm] = useState({ display_name: "", email: "", phone: "", role: "worker" as Exclude<Role, "citizen">, password: "" })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save() {
    if (form.display_name.trim().length < 2) return setError("Enter the person's name.")
    if (!/^\S+@\S+\.\S+$/.test(form.email.trim())) return setError("Enter a valid email.")
    if (form.password.length < 8) return setError("The password needs at least 8 characters.")
    setBusy(true)
    setError(null)
    try {
      onDone(await post<PersonRecord>("/people", { ...form, phone: form.phone.trim() || null }))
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
        {error ? <ErrorNote message={error} /> : null}
        <button type="button" className="btn btn-primary btn-big" onClick={() => void save()} disabled={busy}>
          {busy ? "Creating…" : "Create account"}
        </button>
      </div>
    </Modal>
  )
}

function EditPerson({ person, self, onClose, onDone }: { person: PersonRecord; self: boolean; onClose: () => void; onDone: (person: PersonRecord) => void }) {
  const [role, setRole] = useState<Role>(person.role)
  const [name, setName] = useState(person.display_name)
  const [phone, setPhone] = useState(person.phone ?? "")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save(extra: Partial<{ active: boolean }> = {}) {
    setBusy(true)
    setError(null)
    try {
      onDone(await patch<PersonRecord>(`/people/${person.id}`, { role, display_name: name.trim(), phone: phone.trim(), ...extra }))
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
