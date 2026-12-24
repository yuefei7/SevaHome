import axios from 'axios'
import { BadgeCheck, MapPin } from 'lucide-react'
import { useCallback } from 'react'
import { Link, useParams } from 'react-router'
import { getWorker, type Worker } from '../../api/workers'
import { Avatar } from '../../components/Avatar'
import { LoadError, Loading } from '../../components/ui'
import { formatExperience, formatRupees } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'

/** Returns null if there is no such worker, which is not a connection problem. */
async function findWorker(id: string): Promise<Worker | null> {
  try {
    return await getWorker(id)
  } catch (error) {
    if (axios.isAxiosError(error) && [404, 422].includes(error.response?.status ?? 0)) return null
    throw error
  }
}

const searchLink = 'font-semibold text-brand underline underline-offset-2'

export function WorkerPage() {
  const { id } = useParams()
  const load = useCallback(() => findWorker(id!), [id])
  const { state, reload } = useLoad(load)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  if (!state.data) {
    return (
      <div className="mx-auto max-w-md px-4 py-20 text-center">
        <h1 className="text-3xl font-bold tracking-tight">Worker not found</h1>
        <p className="mt-2 text-neutral-600">They may no longer be taking work.</p>
        <Link to="/workers" className={`${searchLink} mt-4 inline-block`}>
          See other workers
        </Link>
      </div>
    )
  }
  return <Profile worker={state.data} />
}

function Profile({ worker }: { worker: Worker }) {
  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-12 sm:px-6">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
        <Avatar name={worker.full_name} photoUrl={worker.photo_url} size="large" />
        <div className="min-w-0">
          <h1 className="text-3xl font-bold tracking-tight break-words">{worker.full_name}</h1>
          <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-neutral-600">
            <span className="flex items-center gap-1.5">
              <MapPin className="size-4.5" aria-hidden />
              {worker.district}
            </span>
            <span className="flex items-center gap-1.5">
              <BadgeCheck className="size-4.5 text-brand" aria-hidden />
              ID checked
            </span>
            <span>{formatExperience(worker.years_experience)}</span>
          </div>
        </div>
      </div>

      {worker.bio && (
        <section className="mt-10">
          <h2 className="text-xl font-bold">About</h2>
          <p className="mt-2 break-words whitespace-pre-line">{worker.bio}</p>
        </section>
      )}

      <section className="mt-10">
        <h2 className="text-xl font-bold">Services and prices</h2>
        <ul className="mt-3 divide-y divide-neutral-200 border-y border-neutral-200">
          {worker.services.map(({ category, hourly_rate_paisa }) => (
            <li key={category.id} className="flex items-center justify-between gap-6 py-4">
              <div>
                <p className="font-semibold">{category.name}</p>
                <p className="text-sm text-neutral-600">{category.description}</p>
              </div>
              <p className="shrink-0 text-right">
                <span className="font-bold">{formatRupees(hourly_rate_paisa)}</span> an hour
              </p>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-neutral-600">Online booking is not open yet.</p>
      </section>
    </div>
  )
}
