import { useState } from 'react'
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
  SubmitButton,
  SuccessMessage,
  TextField,
} from '../../components/ui'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

export function CustomerDashboard() {
  const { state, reload } = useLoad(getCustomerProfile)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  return <ProfileForm profile={state.data} />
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
    <div className="mx-auto w-full max-w-xl px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight">Your profile</h1>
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
    </div>
  )
}
