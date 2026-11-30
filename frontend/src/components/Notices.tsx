export function Notices() {
  return (
    <div className="grid gap-2 md:grid-cols-2">
      <aside className="rounded-xl border border-forest/15 bg-mint px-3 py-2 text-sm text-ink">
        <p className="font-semibold text-forest">Academic prototype</p>
        <p className="mt-1">
          Independent study. Not a BBMP, BSWML, or GBA system, and it does not accept official complaints.
        </p>
      </aside>
      <aside className="rounded-xl border border-amber/30 bg-white px-3 py-2 text-sm text-ink">
        <p className="font-semibold text-amber">Simulation notice</p>
        <p className="mt-1">
          Workers, vehicles, facilities, and task counts on an operations page are simulated.
          Historical extracts are not today’s roster.
        </p>
      </aside>
    </div>
  )
}
