import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router'
import { listCategories } from '../../api/services'
import { useAuth } from '../../auth/AuthContext'
import { HOME_BY_ROLE } from '../../auth/routes'
import { LoadError, Loading } from '../../components/ui'
import { useLoad } from '../../lib/useLoad'

const primary =
  'rounded-lg bg-white px-6 py-3.5 text-center font-semibold text-brand hover:bg-lavender focus-visible:outline-white'
const secondary =
  'rounded-lg border border-white/60 px-6 py-3.5 text-center font-semibold text-white hover:bg-white/10 focus-visible:outline-white'

export function HomePage() {
  return (
    <>
      <Hero />
      <Services />
    </>
  )
}

function Hero() {
  const { user } = useAuth()
  return (
    <section className="bg-brand text-white">
      <div className="mx-auto w-full max-w-6xl px-4 py-20 sm:px-6">
        <h1 className="max-w-3xl text-4xl leading-tight font-bold tracking-tight text-balance sm:text-6xl">
          Help at home, from people near you
        </h1>
        <p className="mt-6 max-w-xl text-lg text-lavender">
          Sewa Home connects households in Kathmandu, Lalitpur and Bhaktapur with part-time
          workers for cleaning, cooking, care and other jobs around the house.
        </p>
        <div className="mt-10 flex flex-col gap-3 sm:flex-row">
          <Link to="/workers" className={primary}>
            Find a worker
          </Link>
          {user ? (
            <Link to={HOME_BY_ROLE[user.role]} className={secondary}>
              Go to my account
            </Link>
          ) : (
            <Link to="/register?as=provider" className={secondary}>
              Offer your services
            </Link>
          )}
        </div>
      </div>
    </section>
  )
}

function Services() {
  const { state, reload } = useLoad(listCategories)
  return (
    <section className="mx-auto w-full max-w-6xl px-4 py-16 sm:px-6">
      <h2 className="text-3xl font-bold tracking-tight">What do you need help with?</h2>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && (
        <ul className="mt-8 grid gap-x-10 sm:grid-cols-2">
          {state.data.map(({ slug, name, description }) => (
            <li key={slug} className="border-t border-neutral-200">
              <Link
                to={`/workers?category=${slug}`}
                className="group flex h-full items-center justify-between gap-4 py-4"
              >
                <span>
                  <span className="block text-lg font-semibold group-hover:text-brand">{name}</span>
                  <span className="block text-neutral-600">{description}</span>
                </span>
                <ChevronRight className="size-5 shrink-0 text-brand" aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
