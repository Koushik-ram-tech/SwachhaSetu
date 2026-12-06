import { Link } from "react-router-dom"

export function NotFound() {
  return (
    <div className="mx-auto grid min-h-[60vh] max-w-md place-content-center gap-3 px-4 text-center">
      <h1 className="text-3xl font-extrabold">Page not found</h1>
      <p className="text-muted">That page doesn't exist.</p>
      <Link to="/" className="btn btn-primary mx-auto">
        Go home
      </Link>
    </div>
  )
}
