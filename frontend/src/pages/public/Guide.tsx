import { Link } from "react-router-dom"
import type { PhotoKey } from "../../content/photos.ts"
import { CreditedPhoto, PublicLayout } from "./PublicLayout.tsx"

const STREAMS: { title: string; color: string; examples: string; tip: string; photo?: PhotoKey }[] = [
  {
    title: "Wet waste",
    color: "#2f8f5b",
    examples: "Vegetable and fruit peels, leftover food, tea leaves, flowers, garden leaves.",
    tip: "Keep it in its own bin. It can be composted at home or in the ward.",
    photo: "wetWaste",
  },
  {
    title: "Dry waste",
    color: "#2f6fb0",
    examples: "Plastic covers and bottles, paper, cardboard, cans, glass, old clothes.",
    tip: "Rinse and dry containers. Clean dry waste can be recycled.",
    photo: "bins",
  },
  {
    title: "Sanitary waste",
    color: "#b0476f",
    examples: "Used diapers, sanitary pads, condoms, bandages.",
    tip: "Wrap it in paper or a pouch and mark it so collectors can handle it safely.",
  },
  {
    title: "Special care waste",
    color: "#c98a1b",
    examples: "Batteries, bulbs and tube lights, paint cans, expired medicines, chemicals.",
    tip: "Never mix it with other waste. Hand it over separately.",
  },
]

export function Guide() {
  return (
    <PublicLayout>
      <section className="mx-auto grid max-w-6xl gap-10 px-4 py-10 sm:px-6 sm:py-14">
        <div className="grid items-center gap-8 lg:grid-cols-[1.1fr_0.9fr]">
          <div className="grid gap-4">
            <p className="text-sm font-bold tracking-wide text-gold-text uppercase">Waste guide</p>
            <h1 className="text-4xl leading-tight font-extrabold tracking-tight sm:text-5xl">Four bins, not one</h1>
            <p className="text-lg text-muted">
              India's Solid Waste Management Rules, 2026 came into force on 1 April 2026. They ask every household to keep waste in four streams
              (wet, dry, sanitary and special care) so it can be collected without mixing. Here is what goes where.
            </p>
            <p className="text-sm text-muted">
              Source:{" "}
              <a className="font-semibold underline" href="https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2219676" target="_blank" rel="noreferrer">
                Press Information Bureau, 28 January 2026
              </a>
              . This guide is a plain-language summary, not legal advice.
            </p>
          </div>
          <CreditedPhoto name="collectionVan" eager className="aspect-[4/3] rounded-3xl shadow-xl" />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          {STREAMS.map((stream) => (
            <article key={stream.title} className="card grid overflow-hidden p-0">
              {stream.photo ? <CreditedPhoto name={stream.photo} className="aspect-[16/8]" /> : null}
              <div className="grid gap-2 p-5">
                <h2 className="flex items-center gap-2.5 text-xl font-extrabold">
                  <span className="h-4 w-4 rounded-full" style={{ background: stream.color }} aria-hidden="true" />
                  {stream.title}
                </h2>
                <p>{stream.examples}</p>
                <p className="text-sm text-muted">{stream.tip}</p>
              </div>
            </article>
          ))}
        </div>

        <div className="grid items-center overflow-hidden rounded-3xl bg-rail text-ivory lg:h-[26rem] lg:grid-cols-2">
          <CreditedPhoto name="debris" className="h-64 sm:h-80 lg:h-full" imgClassName="object-[center_60%]" />
          <div className="grid gap-3 p-6 sm:p-8">
            <p className="text-sm font-bold tracking-wide text-champagne uppercase">Construction debris</p>
            <h2 className="text-3xl font-extrabold">Rubble is its own problem</h2>
            <p className="text-ivory/80">
              A survey of unauthorised dump sites in and around Bengaluru found that construction and demolition debris made up 41.3 percent of the
              dumped material. Debris is heavy, so SwachhaSetu suggests a tractor or other heavy vehicle for it, not a small auto tipper.
            </p>
            <p className="text-xs text-ivory/55">
              Source: Shwetmala, Chanakya and Ramachandra,{" "}
              <a className="underline" href="https://doi.org/10.5276/jswtm/2021.362" target="_blank" rel="noreferrer">
                Journal of Solid Waste Technology and Management, 2021
              </a>
              .
            </p>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div className="card grid content-start gap-3 p-6">
            <h2 className="text-2xl font-extrabold">Report it on SwachhaSetu</h2>
            <ul className="grid gap-2 text-muted">
              <li>✓ Garbage dumped on a street, footpath or empty plot</li>
              <li>✓ Overflowing public bins</li>
              <li>✓ Construction debris left on the road</li>
              <li>✓ A spot that keeps coming back after it was cleaned</li>
            </ul>
            <Link to="/register" className="btn btn-primary w-fit">
              Report waste <span className="arrow">→</span>
            </Link>
          </div>
          <div className="card grid content-start gap-3 p-6">
            <h2 className="text-2xl font-extrabold">Call the city for these</h2>
            <p className="text-muted">
              SwachhaSetu is an academic project and does not forward reports to any government office. For missed door-to-door collection or an
              official complaint, Bengaluru Solid Waste Management Limited lists:
            </p>
            <ul className="grid gap-1 font-semibold">
              <li>
                Toll-free helpline: <a className="underline" href="tel:1533">1533</a>
              </li>
              <li>WhatsApp: 94481 97197</li>
            </ul>
            <p className="text-xs text-muted">
              As listed on the{" "}
              <a className="underline" href="https://bswml.karnataka.gov.in/174/register-complaint/en" target="_blank" rel="noreferrer">
                BSWML complaints page
              </a>{" "}
              when checked on 1 December 2026. Hazardous, biomedical and electronic waste fall under separate rules.
            </p>
          </div>
        </div>
      </section>
    </PublicLayout>
  )
}
