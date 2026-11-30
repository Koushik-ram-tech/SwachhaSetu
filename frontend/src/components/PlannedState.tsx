export function PlannedState({ title, detail }: { title: string; detail: string }) {
  return (
    <section className="max-w-2xl rounded-3xl border border-dashed border-teal/40 bg-white p-6">
      <p className="text-xs font-semibold uppercase tracking-[0.16em] text-amber">Planned</p>
      <h1 className="mt-2 font-display text-4xl text-forest">{title}</h1>
      <p className="mt-4 text-lg leading-relaxed">{detail}</p>
      <p className="mt-4 text-sm text-teal">No operational sample data is shown on this page.</p>
    </section>
  )
}
