import { useState } from 'react'
import {
  type Category,
  getMyServices,
  listCategories,
  type MyService,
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

const priceInRupees = ({ hourly_rate_paisa }: MyService) =>
  hourly_rate_paisa === null ? '' : String(hourly_rate_paisa / 100)

function ServicesForm({
  categories,
  services,
}: {
  categories: Category[]
  services: MyService[]
}) {
  const [saved, setSaved] = useState(false)
  const [rates, setRates] = useState<Rates>(
    () => new Map(services.map((s) => [s.category.id, priceInRupees(s)])),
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
        Tick the work you do and set your price for one hour, in Nepali rupees. Customers can book
        a job only once it has a price.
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
