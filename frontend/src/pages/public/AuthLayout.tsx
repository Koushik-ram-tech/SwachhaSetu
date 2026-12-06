import type { ReactNode } from "react"
import { Link } from "react-router-dom"
import { LiveOrb } from "../../brand/live-orb.tsx"
import { SetuPulse } from "../../brand/SetuPulse.tsx"
import { Logo } from "../../ui/Logo.tsx"
import { ThemeToggle } from "../../ui/ThemeToggle.tsx"

export function AuthLayout({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
      <aside className="hero-banner relative hidden !rounded-none p-10 lg:flex lg:flex-col">
        <Link to="/" aria-label="SwachhaSetu home" className="w-fit">
          <Logo tone="light" size={40} />
        </Link>
        <div className="my-auto grid gap-8 py-8">
          <SetuPulse className="on-dark text-ivory" />
        </div>
        <div className="grid gap-1">
          <p className="text-2xl font-extrabold tracking-tight">Connecting citizens.</p>
          <p className="text-2xl font-extrabold tracking-tight text-champagne">Creating cleaner cities.</p>
          <p className="mt-3 text-xs text-ivory/50">An independent academic project. Not a government service.</p>
        </div>
      </aside>

      <div className="flex min-h-screen flex-col">
        <header className="flex h-18 items-center justify-between px-5 py-4 sm:px-8">
          <Link to="/" aria-label="SwachhaSetu home" className="lg:invisible">
            <Logo size={34} />
          </Link>
          <ThemeToggle className="border-line text-ink hover:bg-soft" />
        </header>
        <main className="page-in mx-auto grid w-full max-w-md flex-1 content-center gap-6 px-5 pb-12">
          <div className="grid justify-items-start gap-3">
            <span className="lg:hidden">
              <LiveOrb size={64} interactive />
            </span>
            <h1 className="text-[2rem] leading-tight font-extrabold">{title}</h1>
            <p className="text-muted">{subtitle}</p>
          </div>
          <div className="card p-5 sm:p-7">{children}</div>
        </main>
      </div>
    </div>
  )
}
