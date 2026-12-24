import { BadgeCheck, MapPin } from 'lucide-react'
import { type FormEvent, useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'
import { DISTRICTS } from '../../api/auth'
import { MAX_DAYS_AHEAD } from '../../api/availability'
import { type Category, listCategories } from '../../api/services'
import { searchWorkers, type Worker } from '../../api/workers'
import { Avatar } from '../../components/Avatar'
import { RatingSummary } from '../../components/Stars'
import {
  LoadError,
  Loading,
  Pager,
  secondaryButton,
  SelectField,
  SubmitButton,
  TextField,
} from '../../components/ui'
import { formatExperience, formatRupees, nepalDate } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'

const PAGE_SIZE = 12
const FILTER_NAMES = ['q', 'category', 'district', 'max_rate', 'date', 'min_rating'] as const

/** The filters live in the address, so a search can be shared and Back works. */
export function WorkersPage() {
  const { state, reload } = useLoad(listCategories)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  return <Search categories={state.data} />
}

function Search({ categories }: { categories: Category[] }) {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const category = params.get('category') ?? ''
  // The API refuses unknown districts and prices, which someone could type in the address.
  const district = DISTRICTS.find((name) => name === params.get('district')) ?? ''
  const maxRate = Number(params.get('max_rate')) > 0 ? params.get('max_rate')! : ''
  const wantedDate = params.get('date') ?? ''
  const date = /^\d{4}-\d{2}-\d{2}$/.test(wantedDate) && Date.parse(wantedDate) ? wantedDate : ''
  const minRating = ['3', '4', '5'].find((stars) => stars === params.get('min_rating')) ?? ''
  const sort = params.get('sort') === 'rating' ? 'rating' : ''
  const page = Math.max(1, Math.trunc(Number(params.get('page'))) || 1)
  const offset = (page - 1) * PAGE_SIZE

  const load = useCallback(
    () =>
      searchWorkers({
        q: q || undefined,
        category: category || undefined,
        district: district || undefined,
        max_rate_paisa: maxRate ? Math.min(Math.ceil(Number(maxRate) * 100), 1_000_000) : undefined,
        date: date || undefined,
        min_rating: Number(minRating) || undefined,
        sort: sort || undefined,
        limit: PAGE_SIZE,
        offset,
      }),
    [q, category, district, maxRate, date, minRating, sort, offset],
  )
  const { state, reload } = useLoad(load)

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const next = new URLSearchParams()
    for (const name of [...FILTER_NAMES, 'sort']) {
      const value = String(form.get(name) ?? '').trim()
      if (value) next.set(name, value)
    }
    setParams(next)
  }

  function goTo(nextOffset: number) {
    const next = new URLSearchParams(params)
    next.set('page', String(nextOffset / PAGE_SIZE + 1))
    setParams(next)
    window.scrollTo(0, 0)
  }

  const filtered = FILTER_NAMES.some((name) => params.has(name))
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Find a worker</h1>
      {/* The key fills the form in again when Back or a link changes the filters. */}
      <form
        key={[q, category, district, maxRate, date, minRating, sort].join('|')}
        role="search"
        onSubmit={search}
        className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:items-end"
      >
        <TextField
          label="Name or keyword"
          name="q"
          type="search"
          maxLength={100}
          defaultValue={q}
        />
        <SelectField label="Service" name="category" defaultValue={category}>
          <option value="">Any service</option>
          {categories.map(({ slug, name }) => (
            <option key={slug} value={slug}>
              {name}
            </option>
          ))}
        </SelectField>
        <SelectField label="District" name="district" defaultValue={district}>
          <option value="">Any district</option>
          {DISTRICTS.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </SelectField>
        <TextField
          label="Most an hour (Rs)"
          name="max_rate"
          type="number"
          min={1}
          max={10000}
          defaultValue={maxRate}
        />
        <TextField
          label="Free on"
          name="date"
          type="date"
          min={nepalDate()}
          max={nepalDate(MAX_DAYS_AHEAD)}
          defaultValue={date}
        />
        <SelectField label="Rating" name="min_rating" defaultValue={minRating}>
          <option value="">Any rating</option>
          <option value="5">5 stars</option>
          <option value="4">4 stars or more</option>
          <option value="3">3 stars or more</option>
        </SelectField>
        <SelectField label="Show first" name="sort" defaultValue={sort}>
          <option value="">Lowest price</option>
          <option value="rating">Best rating</option>
        </SelectField>
        <div className="self-end">
          <SubmitButton busy={false}>Search</SubmitButton>
        </div>
      </form>

      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.items.length === 0 && (
        <div className="py-16 text-center">
          <p className="text-lg font-semibold">
            {filtered || page > 1 ? 'No workers match this search' : 'No verified workers yet'}
          </p>
          <p className="mt-1 text-neutral-600">
            {filtered || page > 1
              ? 'Try another date or district, a higher price or fewer filters.'
              : 'Workers appear here once an administrator has checked their ID.'}
          </p>
          {(filtered || page > 1) && (
            <Link to="/workers" className={`${secondaryButton} mt-5 inline-block`}>
              Clear filters
            </Link>
          )}
        </div>
      )}
      {state.status === 'done' && state.data.items.length > 0 && (
        <>
          <p role="status" className="mt-8 text-neutral-600">
            {state.data.total === 1 ? '1 worker' : `${state.data.total} workers`},{' '}
            {sort ? 'best rating first' : 'lowest price first'}
          </p>
          <ul className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {state.data.items.map((worker) => (
              <WorkerCard key={worker.id} worker={worker} category={category} date={date} />
            ))}
          </ul>
          <Pager
            offset={offset}
            pageSize={PAGE_SIZE}
            shown={state.data.items.length}
            total={state.data.total}
            onChange={goTo}
          />
        </>
      )}
    </div>
  )
}

/** The price for the chosen service, or the worker's lowest price. */
function Price({ worker, category }: { worker: Worker; category: string }) {
  const chosen = worker.services.find((service) => service.category.slug === category)
  const lowest = Math.min(...worker.services.map((service) => service.hourly_rate_paisa))
  return (
    <p>
      {!chosen && worker.services.length > 1 && 'From '}
      <span className="text-lg font-bold">
        {formatRupees(chosen?.hourly_rate_paisa ?? lowest)}
      </span>{' '}
      an hour
    </p>
  )
}

function WorkerCard({
  worker,
  category,
  date,
}: {
  worker: Worker
  category: string
  date: string
}) {
  return (
    <li className="relative flex flex-col rounded-lg border border-neutral-300 p-5 transition-colors hover:border-brand has-focus-visible:border-brand">
      <div className="flex items-center gap-4">
        <Avatar name={worker.full_name} photoUrl={worker.photo_url} />
        <div className="min-w-0">
          <h2 className="text-lg font-semibold break-words">
            {/* The link covers the whole card. */}
            <Link to={`/workers/${worker.id}${date && `?date=${date}`}`} className="after:absolute after:inset-0">
              {worker.full_name}
            </Link>
          </h2>
          <p className="flex items-center gap-1.5 text-sm text-neutral-600">
            <MapPin className="size-4 shrink-0" aria-hidden />
            {worker.district}
          </p>
          <p className="flex items-center gap-1.5 text-sm text-neutral-600">
            <BadgeCheck className="size-4 shrink-0 text-brand" aria-hidden />
            ID checked
          </p>
        </div>
      </div>
      <p className="mt-4">{worker.services.map((service) => service.category.name).join(', ')}</p>
      <p className="mt-1 mb-4 text-sm text-neutral-600">
        {formatExperience(worker.years_experience)}
        <span className="mt-1 block">
          <RatingSummary average={worker.rating_avg} count={worker.rating_count} />
        </span>
      </p>
      <div className="mt-auto">
        <Price worker={worker} category={category} />
      </div>
    </li>
  )
}
