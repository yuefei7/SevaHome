import { useState } from 'react'
import {
  type Category,
  getMyServices,
  listCategories,
  type ProviderService,
  saveMyServices,
} from '../../api/services'
import {
  type Rates,
  ServicePicker,
  servicesError,
  toOfferedServices,
} from '../../components/ServicePicker'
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
  const [rates, setRates] = useState<Rates>(
    () => new Map(services.map((s) => [s.category.id, String(s.hourly_rate_paisa / 100)])),
  )
  const { errors, busy, onSubmit } = useForm(async () => {
    setSaved(false)
    await saveMyServices(toOfferedServices(rates))
    setSaved(true)
  })

  const problem = errors.form ?? servicesError(errors.fields)

  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight">Services and prices</h1>
      <p className="mt-2 text-neutral-600">
        Tick the work you do and set your price for one hour, in Nepali rupees.
      </p>
      <form onSubmit={onSubmit} className="mt-8">
        <ServicePicker
          categories={categories}
          rates={rates}
          onChange={(next) => {
            setSaved(false)
            setRates(next)
          }}
        />
        <div className="mt-6 space-y-5">
          {problem && <ErrorMessage>{problem}</ErrorMessage>}
          {saved && <SuccessMessage>Services saved</SuccessMessage>}
          <SubmitButton busy={busy}>Save services</SubmitButton>
        </div>
      </form>
    </div>
  )
}
