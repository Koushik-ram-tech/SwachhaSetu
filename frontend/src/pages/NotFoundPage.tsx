import { Link } from "react-router-dom"

export function NotFoundPage() {
  return (
    <section className="mx-auto max-w-xl px-5 py-16">
      <h1 className="font-display text-5xl text-forest">Page not found</h1>
      <p className="mt-4">That address is not part of SwachhaSetu.</p>
      <Link to="/" className="mt-6 inline-block rounded-full bg-forest px-4 py-2 text-white">
        Go to the start
      </Link>
    </section>
  )
}
