import { useEffect } from "react"
import { Link, useLocation } from "react-router-dom"
import { LiveOrb } from "../../brand/live-orb.tsx"
import { PHOTOS } from "../../content/photos.ts"
import { CreditedPhoto, PublicLayout } from "./PublicLayout.tsx"

const PRINCIPLES = [
  {
    title: "Simple for citizens",
    text: "A photo and a pin. No forms about wards or categories unless you want to add them. You follow the report until the spot is clean.",
  },
  {
    title: "People and vehicles together",
    text: "A cleanup fails if the worker arrives but no vehicle comes for the waste. Supervisors assign both in one step, with a suggestion that matches the waste to the right vehicle.",
  },
  {
    title: "Proof, not promises",
    text: "Every cleanup ends with an after photo that a supervisor approves. The citizen sees before and after, and can say if it is still dirty.",
  },
  {
    title: "Private by default",
    text: "Photos are stripped of location data and only the reporter and staff can see them. The public map groups reports into large squares and shows counts only.",
  },
]

export function About() {
  const location = useLocation()
  useEffect(() => {
    if (location.hash === "#credits") document.getElementById("credits")?.scrollIntoView()
  }, [location.hash])

  return (
    <PublicLayout>
      <section className="relative isolate overflow-hidden">
        <CreditedPhoto name="lake" eager className="absolute inset-0 -z-10" imgClassName="opacity-90" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-b from-rail/80 via-rail/70 to-rail" aria-hidden="true" />
        <div className="mx-auto grid max-w-6xl gap-4 px-4 py-20 text-ivory sm:px-6 sm:py-28">
          <p className="text-sm font-bold tracking-wide text-champagne uppercase">About SwachhaSetu · ಸ್ವಚ್ಛ ಸೇತು</p>
          <h1 className="max-w-3xl text-4xl leading-tight font-extrabold tracking-tight sm:text-6xl">A bridge between the people who see waste and the people who clear it</h1>
          <p className="max-w-2xl text-lg text-ivory/80">
            “Setu” means bridge. SwachhaSetu connects citizens, sanitation workers, drivers and supervisors around one simple loop: report, assign,
            clean, collect, approve.
          </p>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-12 px-4 py-14 sm:px-6">
        <div className="grid items-center gap-8 lg:grid-cols-2">
          <div className="grid gap-4">
            <h2 className="text-3xl font-extrabold tracking-tight">The problem</h2>
            <p className="text-muted">
              Bengaluru's crews handle door-to-door collection, street sweeping and the extra piles dumped on roadsides, with a limited number of
              workers and vehicles. Researchers from the Indian Institute of Science surveyed unauthorised dump sites in and around the city and
              recorded 452 of them. They found the dumps in the core area were small and short-lived, which is exactly the kind of waste a quick
              report and a quick crew can fix.
            </p>
            <p className="text-sm text-muted">
              Source:{" "}
              <a className="underline" href="https://doi.org/10.5276/jswtm/2021.362" target="_blank" rel="noreferrer">
                Shwetmala, Chanakya and Ramachandra, 2021
              </a>
              .
            </p>
          </div>
          <CreditedPhoto name="mixedWaste" className="aspect-[4/3] rounded-3xl shadow-xl" />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          {PRINCIPLES.map((item) => (
            <div key={item.title} className="card grid content-start gap-2 p-6">
              <h3 className="text-xl font-extrabold">{item.title}</h3>
              <p className="text-muted">{item.text}</p>
            </div>
          ))}
        </div>

        <div className="grid items-center gap-8 rounded-3xl bg-soft p-6 sm:p-10 lg:grid-cols-[auto_1fr]">
          <LiveOrb size={96} interactive />
          <div className="grid gap-3">
            <h2 className="text-2xl font-extrabold">An academic project, clearly labelled</h2>
            <p className="text-muted">
              SwachhaSetu is an independent MCA research prototype. It is not run by, endorsed by or connected to BBMP, the Greater Bengaluru
              Authority, Bengaluru Solid Waste Management Limited or any other government body. Reports sent here are handled by the staff
              accounts in this system only. For official complaints, use the city's own channels listed in the{" "}
              <Link to="/guide" className="font-semibold underline">
                waste guide
              </Link>
              .
            </p>
          </div>
        </div>

        <div id="credits" className="grid scroll-mt-24 gap-4">
          <h2 className="text-2xl font-extrabold">Photo credits</h2>
          <p className="text-muted">
            Photographs come from Wikimedia Commons under Creative Commons licences. They were resized and converted to WebP. They show the city and
            the work, not SwachhaSetu in use. Map data © OpenStreetMap contributors.
          </p>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {Object.entries(PHOTOS).map(([key, photo]) => (
              <li key={key} className="card grid grid-cols-[4.5rem_1fr] items-center gap-3 p-3">
                <img src={photo.src} alt="" loading="lazy" className="h-16 w-[4.5rem] rounded-lg object-cover" />
                <div className="grid min-w-0 gap-0.5 text-sm">
                  <span className="truncate font-bold">{photo.caption}</span>
                  <span className="truncate text-muted">
                    <a className="underline" href={photo.source} target="_blank" rel="noreferrer">
                      {photo.author}
                    </a>
                    {" · "}
                    <a className="underline" href={photo.licenseUrl} target="_blank" rel="noreferrer license">
                      {photo.license}
                    </a>
                  </span>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </PublicLayout>
  )
}
