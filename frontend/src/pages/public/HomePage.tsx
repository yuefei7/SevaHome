import { Link } from 'react-router'
import { useAuth } from '../../auth/AuthContext'
import { HOME_BY_ROLE } from '../../auth/routes'

const primary =
  'rounded-lg bg-white px-6 py-3.5 text-center font-semibold text-brand hover:bg-lavender focus-visible:outline-white'
const secondary =
  'rounded-lg border border-white/60 px-6 py-3.5 text-center font-semibold text-white hover:bg-white/10 focus-visible:outline-white'

export function HomePage() {
  const { user } = useAuth()
  return (
    <section className="flex flex-1 items-center bg-brand text-white">
      <div className="mx-auto w-full max-w-6xl px-4 py-20 sm:px-6">
        <h1 className="max-w-3xl text-4xl leading-tight font-bold tracking-tight text-balance sm:text-6xl">
          Help at home, from people near you
        </h1>
        <p className="mt-6 max-w-xl text-lg text-lavender">
          Sewa Home connects households in Kathmandu, Lalitpur and Bhaktapur with part-time
          workers for cleaning, cooking, care and other jobs around the house.
        </p>
        <div className="mt-10 flex flex-col gap-3 sm:flex-row">
          {user ? (
            <Link to={HOME_BY_ROLE[user.role]} className={primary}>
              Go to my account
            </Link>
          ) : (
            <>
              <Link to="/register" className={primary}>
                Find help at home
              </Link>
              <Link to="/register?as=provider" className={secondary}>
                Offer your services
              </Link>
            </>
          )}
        </div>
      </div>
    </section>
  )
}
