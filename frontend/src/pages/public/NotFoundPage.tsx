import { Link } from 'react-router'

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-md px-4 py-20 text-center">
      <h1 className="text-3xl font-bold tracking-tight">Page not found</h1>
      <Link
        to="/"
        className="mt-4 inline-block font-semibold text-brand underline underline-offset-2"
      >
        Go to the homepage
      </Link>
    </div>
  )
}
