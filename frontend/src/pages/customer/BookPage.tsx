import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { addAddress, type Address, listAddresses } from '../../api/addresses'
import { DISTRICTS, type District } from '../../api/auth'
import { getSlots, MAX_DAYS_AHEAD, type Slot } from '../../api/availability'
import { createBooking } from '../../api/bookings'
import { FieldProblem, nullIfMissing } from '../../api/errors'
import { getWorker, type Worker } from '../../api/workers'
import {
  ErrorMessage,
  LoadError,
  Loading,
  SelectField,
  SubmitButton,
  TextArea,
  TextField,
} from '../../components/ui'
import {
  formatAddress,
  formatHours,
  formatRupees,
  formatTime,
  nepalDate,
} from '../../lib/format'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

const NEW_ADDRESS = 'new'

export function BookPage() {
  const { id } = useParams()
  const load = useCallback(
    () => Promise.all([nullIfMissing(getWorker(id!)), listAddresses()]),
    [id],
  )
  const { state, reload } = useLoad(load)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  const [worker, addresses] = state.data
  if (!worker) {
    return (
      <div className="mx-auto max-w-md px-4 py-20 text-center">
        <h1 className="text-3xl font-bold tracking-tight">Worker not found</h1>
        <Link
          to="/workers"
          className="mt-4 inline-block font-semibold text-brand underline underline-offset-2"
        >
          See other workers
        </Link>
      </div>
    )
  }
  return <BookingForm worker={worker} savedAddresses={addresses} />
}

function BookingForm({ worker, savedAddresses }: { worker: Worker; savedAddresses: Address[] }) {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [slug, setSlug] = useState(params.get('service') ?? '')
  const service = worker.services.find((s) => s.category.slug === slug) ?? worker.services[0]!
  const [date, setDate] = useState(() => {
    const wanted = params.get('date') ?? ''
    return wanted >= nepalDate() && wanted <= nepalDate(MAX_DAYS_AHEAD) ? wanted : nepalDate(1)
  })
  const [start, setStart] = useState<string>()
  const [hours, setHours] = useState(1)
  const [addresses, setAddresses] = useState(savedAddresses)
  const [addressId, setAddressId] = useState(savedAddresses[0]?.id ?? NEW_ADDRESS)

  const loadSlots = useCallback(
    () => (date ? getSlots(worker.id, date) : Promise.resolve([])),
    [worker.id, date],
  )
  const slots = useLoad(loadSlots)
  const slot =
    slots.state.status === 'done' ? slots.state.data.find((s) => s.start === start) : undefined

  function chooseSlot(next: Slot) {
    setStart(next.start)
    setHours((current) => Math.min(current, next.max_hours))
  }

  const { errors, busy, onSubmit } = useForm(async (values) => {
    if (!slot) throw new FieldProblem('start', 'Choose a start time')
    let address_id = addressId
    if (address_id === NEW_ADDRESS) {
      const address = await addAddress({
        district: values.district as District,
        municipality: values.municipality!,
        ward_no: Number(values.ward_no),
        tole: values.tole!,
        landmark: values.landmark!,
      })
      // Selected now, so trying again after a problem does not save it twice.
      setAddresses((current) => [address, ...current])
      setAddressId(address.id)
      address_id = address.id
    }
    try {
      const booking = await createBooking({
        provider_id: worker.id,
        category_id: service.category.id,
        address_id,
        start: slot.start,
        hours,
        care_notes: values.care_notes ?? '',
      })
      navigate(`/customer/bookings/${booking.id}`, { state: { justSent: true } })
    } catch (error) {
      // Someone may have taken the time, so show what is still free.
      slots.reload()
      throw error
    }
  })

  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight break-words">Book {worker.full_name}</h1>
      <form onSubmit={onSubmit} className="mt-8 space-y-10">
        <section className="space-y-5">
          <h2 className="text-xl font-bold">Work and time</h2>
          <SelectField
            label="Service"
            value={service.category.slug}
            onChange={(event) => setSlug(event.target.value)}
          >
            {worker.services.map(({ category, hourly_rate_paisa }) => (
              <option key={category.id} value={category.slug}>
                {category.name}, {formatRupees(hourly_rate_paisa)} an hour
              </option>
            ))}
          </SelectField>
          <TextField
            label="Date"
            type="date"
            required
            min={nepalDate()}
            max={nepalDate(MAX_DAYS_AHEAD)}
            value={date}
            onChange={(event) => setDate(event.target.value)}
          />
          <fieldset>
            <legend className="text-sm font-semibold">Start time</legend>
            {slots.state.status === 'loading' && (
              <p role="status" className="mt-2 text-neutral-600">
                Looking for free times
              </p>
            )}
            {slots.state.status === 'error' && <LoadError onRetry={slots.reload} />}
            {slots.state.status === 'done' && slots.state.data.length === 0 && (
              <p role="status" className="mt-2 text-neutral-600">
                {date ? 'No free times on this date. Try another one.' : 'Choose a date first.'}
              </p>
            )}
            {slots.state.status === 'done' && slots.state.data.length > 0 && (
              <div className="mt-2 grid grid-cols-3 gap-2 sm:grid-cols-5">
                {slots.state.data.map((option) => (
                  <label
                    key={option.start}
                    className="cursor-pointer rounded-lg border border-neutral-400 py-2.5 text-center font-semibold tabular-nums hover:bg-lavender has-checked:border-brand has-checked:bg-brand has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-brand"
                  >
                    <input
                      type="radio"
                      name="start"
                      value={option.start}
                      checked={option.start === start}
                      onChange={() => chooseSlot(option)}
                      className="sr-only"
                    />
                    {formatTime(option.start)}
                  </label>
                ))}
              </div>
            )}
            {errors.fields.start && !slot && (
              <p role="alert" className="mt-1.5 text-sm text-red-700">
                {errors.fields.start}
              </p>
            )}
          </fieldset>
          <SelectField
            label="How long"
            disabled={!slot}
            hint={slot ? undefined : 'Choose a start time first'}
            value={hours}
            onChange={(event) => setHours(Number(event.target.value))}
            error={errors.fields.hours}
          >
            {(slot ? Array.from({ length: slot.max_hours }, (_, i) => i + 1) : [hours]).map((count) => (
              <option key={count} value={count}>
                {formatHours(count)}
              </option>
            ))}
          </SelectField>
        </section>

        <section className="space-y-5">
          <h2 className="text-xl font-bold">Address</h2>
          {addresses.length > 0 && (
            <SelectField
              label="Where should they come?"
              value={addressId}
              onChange={(event) => setAddressId(event.target.value)}
            >
              {addresses.map((address) => (
                <option key={address.id} value={address.id}>
                  {formatAddress(address)}
                </option>
              ))}
              <option value={NEW_ADDRESS}>Another address</option>
            </SelectField>
          )}
          {addressId === NEW_ADDRESS && (
            <AddressFields errors={errors.fields} defaultDistrict={worker.district} />
          )}
          <p className="text-neutral-600">
            Only the district is shown until {worker.full_name} accepts.
          </p>
        </section>

        {service.category.is_care_service && (
          <section className="space-y-5">
            <h2 className="text-xl font-bold">Care details</h2>
            <TextArea
              label="Who needs care, their routine, and who to call in an emergency"
              name="care_notes"
              rows={5}
              required
              minLength={10}
              maxLength={1000}
              hint="The worker can read this only after accepting."
              error={errors.fields.care_notes}
            />
          </section>
        )}

        <section className="space-y-5">
          <div className="flex items-baseline justify-between border-y border-neutral-200 py-4">
            <span>
              {formatHours(hours)} of {service.category.name.toLowerCase()}
            </span>
            <span className="text-xl font-bold">
              {formatRupees(service.hourly_rate_paisa * hours)}
            </span>
          </div>
          {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
          <SubmitButton busy={busy}>Send request</SubmitButton>
          <p className="text-neutral-600">
            You pay nothing now. If there is no answer within 24 hours, the request is cancelled.
          </p>
        </section>
      </form>
    </div>
  )
}

function AddressFields({
  errors,
  defaultDistrict,
}: {
  errors: Record<string, string>
  defaultDistrict: District
}) {
  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <SelectField
        label="District"
        name="district"
        defaultValue={defaultDistrict}
        error={errors.district}
      >
        {DISTRICTS.map((district) => (
          <option key={district}>{district}</option>
        ))}
      </SelectField>
      <TextField
        label="Municipality"
        name="municipality"
        required
        minLength={2}
        maxLength={60}
        error={errors.municipality}
      />
      <TextField
        label="Ward number"
        name="ward_no"
        type="number"
        required
        min={1}
        max={32}
        error={errors.ward_no}
      />
      <TextField
        label="Tole or street"
        name="tole"
        required
        minLength={2}
        maxLength={100}
        error={errors.tole}
      />
      <div className="sm:col-span-2">
        <TextField
          label="Landmark (optional)"
          name="landmark"
          maxLength={200}
          hint="Something nearby that is easy to find"
          error={errors.landmark}
        />
      </div>
    </div>
  )
}
