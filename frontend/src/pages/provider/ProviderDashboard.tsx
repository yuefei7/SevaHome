import { useState } from 'react'
import { DISTRICTS, type District } from '../../api/auth'
import {
  getProviderProfile,
  type ProviderProfile,
  updateProviderProfile,
  type VerificationStatus,
} from '../../api/profiles'
import { useAuth } from '../../auth/AuthContext'
import {
  ErrorMessage,
  LoadError,
  Loading,
  SelectField,
  SubmitButton,
  SuccessMessage,
  TextArea,
  TextField,
} from '../../components/ui'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

const VERIFICATION: Record<VerificationStatus, { title: string; note: string }> = {
  unsubmitted: {
    title: 'Not verified yet',
    note: 'Customers can book you once an administrator has checked your ID.',
  },
  pending: { title: 'ID being checked', note: 'An administrator is reviewing your document.' },
  approved: { title: 'Verified', note: 'Customers can book you.' },
  rejected: { title: 'ID not accepted', note: 'Your document could not be verified.' },
}

export function ProviderDashboard() {
  const { state, reload } = useLoad(getProviderProfile)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  return <ProfileForm profile={state.data} />
}

function ProfileForm({ profile }: { profile: ProviderProfile }) {
  const { setFullName } = useAuth()
  const [saved, setSaved] = useState(false)
  const verification = VERIFICATION[profile.verification_status]
  const { errors, busy, onSubmit } = useForm(async (values) => {
    setSaved(false)
    const updated = await updateProviderProfile({
      full_name: values.full_name,
      phone: values.phone,
      bio: values.bio,
      district: values.district as District,
      years_experience: Number(values.years_experience),
    })
    setFullName(updated.full_name)
    setSaved(true)
  })

  return (
    <div className="mx-auto w-full max-w-xl px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight">Your worker profile</h1>
      <div className="mt-6 rounded-lg bg-lavender px-4 py-3.5">
        <p className="font-semibold">{verification.title}</p>
        <p className="mt-0.5 text-neutral-700">{verification.note}</p>
      </div>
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
        <div className="grid gap-5 sm:grid-cols-2">
          <SelectField
            label="District you work in"
            name="district"
            defaultValue={profile.district}
            error={errors.fields.district}
          >
            {DISTRICTS.map((district) => (
              <option key={district}>{district}</option>
            ))}
          </SelectField>
          <TextField
            label="Years of experience"
            name="years_experience"
            type="number"
            min={0}
            max={60}
            required
            defaultValue={profile.years_experience}
            error={errors.fields.years_experience}
          />
        </div>
        <TextArea
          label="About you"
          name="bio"
          rows={5}
          maxLength={1000}
          hint="Describe the work you do. Leave out your phone number and address."
          defaultValue={profile.bio}
          error={errors.fields.bio}
        />
        <SubmitButton busy={busy}>Save profile</SubmitButton>
      </form>
    </div>
  )
}
