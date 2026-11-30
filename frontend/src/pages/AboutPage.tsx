export function AboutPage() {
  return (
    <article className="max-w-3xl">
      <h1 className="font-display text-5xl text-forest">About this prototype</h1>
      <p className="mt-4 text-lg leading-relaxed">
        SwachhaSetu is an MCA research prototype about verification-aware coordination of
        sanitation workers and heterogeneous collection vehicles. The pilot area under study is
        historical Ejipura, Ward 148. Its 2017 microplan text is unresolved and is not loaded
        in this stage.
      </p>
      <h2 className="mt-8 font-display text-3xl text-forest">What you can do now</h2>
      <p className="mt-3 leading-relaxed">
        Create a citizen account, or sign in with a local development role. Each role has its
        own navigation. Signing in does not grant a second role, and registration always creates
        a citizen.
      </p>
      <h2 className="mt-8 font-display text-3xl text-forest">What this stage refuses to show</h2>
      <p className="mt-3 leading-relaxed">
        There is no live municipal feed, no official ward polygon, and no performance dashboard.
        Household counts, vehicle registrations, and cleanup totals from the historical extract
        stay in the research notes until a later import says where each figure came from.
      </p>
      <h2 className="mt-8 font-display text-3xl text-forest">Where it runs</h2>
      <p className="mt-3 leading-relaxed">
        This copy runs on your machine. A later stage may place the web and API containers on
        AWS and keep the database on hosted Supabase. That deployment has not been created, and
        this screen is not connected to a cloud account.
      </p>
    </article>
  )
}
