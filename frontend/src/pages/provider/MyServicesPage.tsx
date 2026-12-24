import { useState } from 'react'
import {
  type Category,
  getMyServices,
  listCategories,
  type ProviderService,
  saveMyServices,
} from '../../api/services'
import {
  ErrorMessage,
  LoadError,
  Loading,
  SubmitButton,
  SuccessMessage,
} from '../../components/ui'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

const load = () => Promise.all([listCategories(), getMyServices()])

export function MyServicesPage() {
  const { state, reload } = useLoad(load)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  const [categories, services] = state.data
  return <ServicesForm categories={categories} services={services} />
}

function ServicesForm({
  categories,
  services,
}: {
  categories: Category[]
  services: ProviderService[]
}) {
  const [saved, setSaved] = useState(false)
  const [rates, setRates] = useState(
    () => new Map(services.map((s) => [s.category.id, String(s.hourly_rate_paisa / 100)])),
  )
  const { errors, busy, onSubmit } = useForm(async () => {
    setSaved(false)
    await saveMyServices(
      [...rates].map(([category_id, rupees]) => ({
        category_id,
        hourly_rate_paisa: Math.round(Number(rupees) * 100),
      })),
    )
    setSaved(true)
  })

  function change(id: string, rupees: string | null) {
    setSaved(false)
    setRates((current) => {
      const next = new Map(current)
      if (rupees === null) next.delete(id)
      else next.set(id, rupees)
      return next
    })
  }

  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight">Services and prices</h1>
      <p className="mt-2 text-neutral-600">
        Tick the work you do and set your price for one hour, in Nepali rupees.
      </p>
      <form onSubmit={onSubmit} className="mt-8">
        <ul className="divide-y divide-neutral-200 border-y border-neutral-200">
          {categories.map((category) => {
            const rate = rates.get(category.id)
            return (
              <li
                key={category.id}
                className="flex min-h-22 flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4"
              >
                <label className="flex min-w-60 flex-1 cursor-pointer gap-3">
                  <input
                    type="checkbox"
                    checked={rate !== undefined}
                    onChange={(event) => change(category.id, event.target.checked ? '' : null)}
                    className="mt-1 size-4.5 shrink-0 accent-brand"
                  />
                  <span>
                    <span className="block font-semibold">{category.name}</span>
                    <span className="block text-sm text-neutral-600">{category.description}</span>
                  </span>
                </label>
                {rate !== undefined && (
                  <label className="flex items-center gap-2">
                    <span aria-hidden>Rs</span>
                    <input
                      type="number"
                      aria-label={`Hourly price for ${category.name}, in rupees`}
                      required
                      min={1}
                      max={10000}
                      step="any"
                      value={rate}
                      onChange={(event) => change(category.id, event.target.value)}
                      className="w-28 rounded-lg border border-neutral-400 px-3 py-2 tabular-nums focus:border-brand focus:outline-2 focus:outline-offset-0 focus:outline-brand/25"
                    />
                    <span aria-hidden className="text-neutral-600">
                      an hour
                    </span>
                  </label>
                )}
              </li>
            )
          })}
        </ul>
        <div className="mt-6 space-y-5">
          {(errors.form ?? errors.fields.services) && (
            <ErrorMessage>{errors.form ?? errors.fields.services}</ErrorMessage>
          )}
          {errors.fields.hourly_rate_paisa && (
            <ErrorMessage>Each price must be between Rs 1 and Rs 10,000.</ErrorMessage>
          )}
          {saved && <SuccessMessage>Services saved</SuccessMessage>}
          <SubmitButton busy={busy}>Save services</SubmitButton>
        </div>
      </form>
    </div>
  )
}
