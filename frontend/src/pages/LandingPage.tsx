import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { apiBaseUrl } from "../lib/supabase.ts"

export function LandingPage() {
  const [health, setHealth] = useState<"checking" | "ok" | "down">("checking")

  useEffect(() => {
    const controller = new AbortController()
    fetch(`${apiBaseUrl.replace(/\/$/, "")}/health`, { signal: controller.signal })
      .then((response) => setHealth(response.ok ? "ok" : "down"))
      .catch(() => setHealth("down"))
    return () => controller.abort()
  }, [])

  const healthText =
    health === "checking"
      ? "Checking the local API…"
      : health === "ok"
        ? "The local API health check answered."
        : "The local API is not answering. Start it before using protected routes."

  return (
    <section className="grid gap-8 lg:grid-cols-[1.3fr_0.7fr]">
      <div>
        <p className="text-sm font-semibold uppercase tracking-[0.18em] text-teal">Bengaluru study prototype</p>
        <h1 className="mt-3 max-w-3xl font-display text-5xl text-forest sm:text-6xl">
          Connecting citizens. Creating cleaner cities.
        </h1>
        <p className="mt-3 font-display text-2xl text-teal" lang="kn">
          ಸ್ವಚ್ಛ ಸೇತು
        </p>
        <p className="mt-6 max-w-2xl text-lg leading-relaxed">
          SwachhaSetu studies how a ward supervisor could coordinate sanitation teams and a
          mixed collection fleet when citizen reports change the day’s work. Stage 1 is the
          local shell: accounts, roles, and ward boundaries. It does not plan routes or score a
          city.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link to="/register" className="rounded-full bg-forest px-5 py-3 text-white">
            Register as a citizen
          </Link>
          <Link to="/about" className="rounded-full border border-forest/20 px-5 py-3 text-forest">
            Read the scope
          </Link>
        </div>
      </div>
      <div className="grid content-start gap-4">
        <article className="rounded-3xl bg-white p-5 shadow-sm">
          <h2 className="font-display text-2xl text-forest">Available in this stage</h2>
          <ul className="mt-3 grid gap-2 text-sm leading-6">
            <li>Citizen registration and sign-in</li>
            <li>Separate spaces for five roles</li>
            <li>A profile name you can edit</li>
            <li>Ward visibility limited to an assignment</li>
          </ul>
        </article>
        <article className="rounded-3xl border border-dashed border-teal/40 bg-white/70 p-5">
          <h2 className="font-display text-2xl text-teal">Not built yet</h2>
          <p className="mt-3 text-sm leading-6">
            Complaints, photographs, route planning, disruption recovery, and the litter
            detector stay on their own pages as planned work. Those pages do not invent counts.
          </p>
        </article>
        <p className="text-sm text-teal" role="status">
          {healthText}
        </p>
      </div>
    </section>
  )
}
