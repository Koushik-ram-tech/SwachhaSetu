export function Notices() {
  return (
    <div className="grid gap-2 text-sm leading-5 text-teal sm:grid-cols-2">
      <p className="rounded-2xl bg-mint px-3 py-2">
        <span className="font-semibold text-forest">Academic prototype</span>
        <span className="mt-0.5 block">Independent study. Not a BBMP, BSWML, or GBA system, and it does not accept official complaints.</span>
      </p>
      <p className="rounded-2xl border border-forest/10 bg-white px-3 py-2">
        <span className="font-semibold text-amber">Simulation notice</span>
        <span className="mt-0.5 block">
          Workers, vehicles, facilities, and task counts on an operations page are simulated. Historical extracts are not today’s roster.
        </span>
      </p>
    </div>
  )
}
