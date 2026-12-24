import { useState } from 'react'
import { type Address, listAddresses, removeAddress } from '../../api/addresses'
import {
  type CustomerProfile,
  getCustomerProfile,
  updateCustomerProfile,
} from '../../api/profiles'
import { useAuth } from '../../auth/AuthContext'
import {
  ErrorMessage,
  LoadError,
  Loading,
  secondaryButton,
  SubmitButton,
  SuccessMessage,
  TextField,
} from '../../components/ui'
import { formatAddress } from '../../lib/format'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

const load = () => Promise.all([getCustomerProfile(), listAddresses()])

export function CustomerDashboard() {
  const { state, reload } = useLoad(load)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  const [profile, addresses] = state.data
  return (
    <div className="mx-auto w-full max-w-xl px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight">Your profile</h1>
      <ProfileForm profile={profile} />
      <SavedAddresses initial={addresses} />
    </div>
  )
}

function ProfileForm({ profile }: { profile: CustomerProfile }) {
  const { setFullName } = useAuth()
  const [saved, setSaved] = useState(false)
  const { errors, busy, onSubmit } = useForm(async (values) => {
    setSaved(false)
    const updated = await updateCustomerProfile({
      full_name: values.full_name,
      phone: values.phone,
    })
    setFullName(updated.full_name)
    setSaved(true)
  })

  return (
    <form onSubmit={onSubmit} className="mt-8 space-y-5">
      {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
      {saved && <SuccessMessage>Profile saved</SuccessMessage>}
      <TextField
        label="Full name"
        name="full_name"
        autoComplete="name"
        required
        minLength={2}
        maxLength={100}
        defaultValue={profile.full_name}
        error={errors.fields.full_name}
      />
      <TextField label="Email" type="email" disabled defaultValue={profile.email} />
      <TextField
        label="Mobile number"
        name="phone"
        type="tel"
        autoComplete="tel"
        required
        maxLength={30}
        defaultValue={profile.phone}
        error={errors.fields.phone}
      />
      <SubmitButton busy={busy}>Save profile</SubmitButton>
    </form>
  )
}

function SavedAddresses({ initial }: { initial: Address[] }) {
  const [addresses, setAddresses] = useState(initial)
  const [failed, setFailed] = useState(false)

  async function remove(id: string) {
    setFailed(false)
    try {
      await removeAddress(id)
      setAddresses((current) => current.filter((address) => address.id !== id))
    } catch {
      setFailed(true)
    }
  }

  return (
    <section className="mt-12">
      <h2 className="text-xl font-bold">Saved addresses</h2>
      {failed && (
        <div className="mt-3">
          <ErrorMessage>The address could not be removed. Try again.</ErrorMessage>
        </div>
      )}
      {addresses.length === 0 ? (
        <p className="mt-2 text-neutral-600">
          The address you give when booking a worker is saved here.
        </p>
      ) : (
        <ul className="mt-3 divide-y divide-neutral-200 border-y border-neutral-200">
          {addresses.map((address) => (
            <li key={address.id} className="flex items-center justify-between gap-4 py-3">
              <span className="min-w-0 break-words">{formatAddress(address)}</span>
              <button
                type="button"
                className={secondaryButton}
                aria-label={`Remove ${formatAddress(address)}`}
                onClick={() => void remove(address.id)}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
