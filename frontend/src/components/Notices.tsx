export function Notices() {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <aside className="rounded-2xl border border-forest/15 bg-mint px-4 py-3 text-sm text-ink">
        <p className="font-semibold text-forest">Academic prototype</p>
        <p className="mt-1">
          SwachhaSetu is an independent academic prototype. It is not a BBMP, BSWML, or GBA
          system, and it does not accept official complaints.
        </p>
      </aside>
      <aside className="rounded-2xl border border-amber/30 bg-white px-4 py-3 text-sm text-ink">
        <p className="font-semibold text-amber">Simulation notice</p>
        <p className="mt-1">
          Later stages label operational figures as simulations or historical extracts. This
          foundation does not display municipal performance statistics.
        </p>
      </aside>
    </div>
  )
}
