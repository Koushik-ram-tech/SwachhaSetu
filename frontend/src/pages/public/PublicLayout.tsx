import { useEffect, useState } from "react"
import type { ReactNode } from "react"
import { Link, NavLink, useLocation } from "react-router-dom"
import { PHOTOS, type PhotoKey } from "../../content/photos.ts"
import { useAuth } from "../../auth/useAuth.ts"
import { homePath } from "../../auth/types.ts"
import { Logo } from "../../ui/Logo.tsx"
import { ThemeToggle } from "../../ui/ThemeToggle.tsx"

export const PUBLIC_LINKS = [
  { to: "/how-it-works", label: "How it works" },
  { to: "/map", label: "Live map" },
  { to: "/guide", label: "Waste guide" },
  { to: "/about", label: "About" },
] as const

/** A photo with its licence credit, as CC BY and CC BY-SA require. */
export function CreditedPhoto({
  name,
  className = "",
  imgClassName = "",
  eager,
}: {
  name: PhotoKey
  className?: string
  imgClassName?: string
  eager?: boolean
}) {
  const photo = PHOTOS[name]
  return (
    <figure className={`relative m-0 overflow-hidden ${className}`}>
      <img
        src={photo.src}
        alt={photo.alt}
        loading={eager ? "eager" : "lazy"}
        decoding="async"
        className={`h-full w-full object-cover ${imgClassName}`}
      />
      <figcaption className="absolute right-2 bottom-2 max-w-[90%] truncate rounded-full bg-black/55 px-2.5 py-1 text-[0.65rem] font-semibold text-white/90 backdrop-blur-sm">
        <a href={photo.source} target="_blank" rel="noreferrer" className="hover:underline">
          {photo.author}
        </a>
        {" · "}
        <a href={photo.licenseUrl} target="_blank" rel="noreferrer license" className="hover:underline">
          {photo.license}
        </a>
      </figcaption>
    </figure>
  )
}

export function PublicLayout({ children }: { children: ReactNode }) {
  const auth = useAuth()
  const location = useLocation()
  const [open, setOpen] = useState(false)
  const [lastPath, setLastPath] = useState(location.pathname)
  if (lastPath !== location.pathname) {
    setLastPath(location.pathname)
    setOpen(false)
  }

  useEffect(() => {
    window.scrollTo({ top: 0 })
  }, [location.pathname])

  const account = auth.account
  return (
    <div className="flex min-h-screen flex-col bg-paper text-ink">
      <header className="sticky top-0 z-[1000] border-b border-line/70 bg-paper/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
          <Link to="/" aria-label="SwachhaSetu home">
            <Logo size={32} />
          </Link>
          <nav className="hidden items-center gap-1 md:flex" aria-label="Main">
            {PUBLIC_LINKS.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                className={({ isActive }) =>
                  `rounded-full px-3.5 py-2 text-sm font-bold transition-colors ${isActive ? "bg-soft text-ink" : "text-muted hover:text-ink"}`
                }
              >
                {link.label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            <ThemeToggle className="border-line text-ink hover:bg-soft" />
            {account ? (
              <Link to={homePath(account.roles)} className="btn btn-primary hidden sm:inline-flex">
                Open the app
              </Link>
            ) : (
              <>
                <Link to="/sign-in" className="btn btn-outline hidden sm:inline-flex">
                  Sign in
                </Link>
                <Link to="/register" className="btn btn-primary hidden sm:inline-flex">
                  Report waste
                </Link>
              </>
            )}
            <button
              type="button"
              className="grid h-10 w-10 place-items-center rounded-full border border-line md:hidden"
              aria-expanded={open}
              aria-label={open ? "Close menu" : "Open menu"}
              onClick={() => setOpen((value) => !value)}
            >
              <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                {open ? <path d="M4 4l10 10M14 4L4 14" /> : <path d="M2 5h14M2 9h14M2 13h14" />}
              </svg>
            </button>
          </div>
        </div>
        {open ? (
          <nav className="page-in grid gap-1 border-t border-line px-4 py-3 md:hidden" aria-label="Main">
            {PUBLIC_LINKS.map((link) => (
              <NavLink key={link.to} to={link.to} className="rounded-xl px-3 py-2.5 font-bold hover:bg-soft">
                {link.label}
              </NavLink>
            ))}
            {account ? (
              <Link to={homePath(account.roles)} className="btn btn-primary mt-1">
                Open the app
              </Link>
            ) : (
              <div className="mt-1 grid grid-cols-2 gap-2">
                <Link to="/sign-in" className="btn btn-outline">
                  Sign in
                </Link>
                <Link to="/register" className="btn btn-primary">
                  Report waste
                </Link>
              </div>
            )}
          </nav>
        ) : null}
      </header>
      <main className="flex-1">{children}</main>
      <PublicFooter />
    </div>
  )
}

export function PublicFooter() {
  return (
    <footer className="bg-rail text-ivory">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-[1.4fr_1fr_1fr]">
        <div className="grid content-start gap-3">
          <Logo tone="light" size={34} />
          <p className="max-w-sm text-sm text-ivory/70">Connecting citizens. Creating cleaner cities.</p>
          <p className="max-w-sm text-xs text-ivory/50">
            An independent academic project for Bengaluru. Not a government service, and reports here are not sent to any government
            office.
          </p>
        </div>
        <div className="grid content-start gap-2 text-sm">
          <p className="font-extrabold text-champagne">Explore</p>
          <Link to="/" className="text-ivory/75 hover:text-ivory">
            Home
          </Link>
          {PUBLIC_LINKS.map((link) => (
            <Link key={link.to} to={link.to} className="text-ivory/75 hover:text-ivory">
              {link.label}
            </Link>
          ))}
        </div>
        <div className="grid content-start gap-2 text-sm">
          <p className="font-extrabold text-champagne">Get started</p>
          <Link to="/register" className="text-ivory/75 hover:text-ivory">
            Create an account
          </Link>
          <Link to="/sign-in" className="text-ivory/75 hover:text-ivory">
            Sign in
          </Link>
          <Link to="/about#credits" className="text-ivory/75 hover:text-ivory">
            Photo credits
          </Link>
        </div>
      </div>
    </footer>
  )
}
