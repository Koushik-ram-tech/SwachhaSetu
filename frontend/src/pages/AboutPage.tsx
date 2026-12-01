export function AboutPage() {
  return (
    <article className="mx-auto grid max-w-3xl gap-8 px-5 py-12">
      <header>
        <p className="text-sm font-semibold text-amber">How it works</p>
        <h1 className="mt-3 text-5xl text-forest">A quieter way to coordinate a collection day.</h1>
        <p className="mt-4 text-lg leading-relaxed text-teal">
          SwachhaSetu connects a citizen account, a ward team, the vehicles they share, and the
          tasks waiting for that day. The study area is historical Ejipura, Ward 148.
        </p>
      </header>
      <section className="grid gap-3 sm:grid-cols-3">
        <Step n="1" title="Sign in" detail="Citizens register here. Other roles use an account that was already assigned." />
        <Step n="2" title="Check the day" detail="A supervisor sees who is present, which vehicles are free, and which tasks are waiting." />
        <Step n="3" title="Review a plan" detail="The route planner proposes a simulated plan. A person approves it. It is not dispatched." />
      </section>
      <section className="surface p-5">
        <h2 className="text-2xl text-forest">What stays out of this product</h2>
        <p className="mt-3 leading-relaxed text-teal">
          There is no live municipal feed and no official ward boundary. Complaint photos,
          disruption recovery, and a litter detector are planned and are not available yet.
          This copy runs on your machine. It is not connected to a cloud account.
        </p>
      </section>
    </article>
  )
}

function Step({ n, title, detail }: { n: string; title: string; detail: string }) {
  return (
    <section className="surface p-4">
      <p className="text-sm font-semibold text-amber">{n}</p>
      <h2 className="mt-2 text-xl text-forest">{title}</h2>
      <p className="mt-2 text-sm leading-6 text-teal">{detail}</p>
    </section>
  )
}
