import { useState } from 'react'
import { Link } from 'react-router'
import { DISTRICTS, type District } from '../../api/auth'
import { getMyCommission, type MyCommission } from '../../api/commission'
import { toFormErrors } from '../../api/errors'
import {
  getProviderProfile,
  type ProviderProfile,
  updateProviderProfile,
  uploadPhoto,
  type VerificationStatus,
} from '../../api/profiles'
import { useAuth } from '../../auth/AuthContext'
import { Avatar } from '../../components/Avatar'
import { RatingSummary } from '../../components/Stars'
import {
  ErrorMessage,
  LoadError,
  Loading,
  secondaryButton,
  SelectField,
  SubmitButton,
  SuccessMessage,
  TextArea,
  TextField,
} from '../../components/ui'
import { formatRupees } from '../../lib/format'
import { fileProblem } from '../../lib/files'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'
import { useLiveEvents } from '../../live/LiveContext'

const VERIFICATION: Record<VerificationStatus, { title: string; note: string }> = {
  unsubmitted: {
    title: 'Not verified yet',
    note: 'Customers can find you once an administrator has checked your ID.',
  },
  pending: { title: 'ID being checked', note: 'An administrator is reviewing your document.' },
  approved: {
    title: 'Verified',
    note: 'Customers can book you once your jobs have prices and you have set working hours.',
  },
  rejected: {
    title: 'ID not accepted',
    note: 'Open the ID check page to see why and send another document.',
  },
}

const load = () => Promise.all([getProviderProfile(), getMyCommission()])

export function ProviderDashboard() {
  const { state, reload, refresh } = useLoad(load)
  useLiveEvents((event) => {
    if (event.type === 'notification.new' && event.notification.type.match(/^(id|review)_/)) refresh()
  })
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  const [profile, commission] = state.data
  return (
    <div className="mx-auto w-full max-w-xl px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight">Your worker profile</h1>
      <StatusNote status={profile.verification_status} />
      {profile.rating_count > 0 && (
        <p className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-1">
          <RatingSummary average={profile.rating_avg} count={profile.rating_count} />
          <Link
            to={`/workers/${profile.id}`}
            className="font-semibold text-brand underline underline-offset-2"
          >
            See your public page
          </Link>
        </p>
      )}
      <CommissionNote commission={commission} />
      <PhotoForm profile={profile} />
      <ProfileForm profile={profile} />
    </div>
  )
}

function StatusNote({ status }: { status: VerificationStatus }) {
  const { title, note } = VERIFICATION[status]
  return (
    <div className="mt-6 rounded-lg bg-lavender px-4 py-3.5">
      <p className="font-semibold">{title}</p>
      <p className="mt-0.5 text-neutral-700">{note}</p>
      {(status === 'unsubmitted' || status === 'rejected') && (
        <Link
          to="/provider/verification"
          className="mt-2 inline-block font-semibold text-brand underline underline-offset-2"
        >
          Send your ID
        </Link>
      )}
      {status === 'approved' && (
        <Link
          to="/provider/services"
          className="mt-2 inline-block font-semibold text-brand underline underline-offset-2"
        >
          Check your prices
        </Link>
      )}
    </div>
  )
}

function CommissionNote({ commission }: { commission: MyCommission }) {
  const { free_jobs, free_jobs_left, rate_percent, owed_paisa } = commission
  return (
    <section className="mt-8">
      <h2 className="text-xl font-bold">Commission</h2>
      <p className="mt-2">
        {free_jobs_left > 0
          ? `Your first ${free_jobs} finished jobs are free, and you have ${free_jobs_left} left. After that, Sewa Home takes ${rate_percent}% of the price of each job.`
          : `Sewa Home takes ${rate_percent}% of the price of each job you finish.`}
      </p>
      {owed_paisa > 0 && (
        <p className="mt-2 font-semibold">
          You owe Sewa Home {formatRupees(owed_paisa)} from jobs paid in cash.
        </p>
      )}
    </section>
  )
}

function PhotoForm({ profile }: { profile: ProviderProfile }) {
  const [photoUrl, setPhotoUrl] = useState(profile.photo_url)
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  async function upload(file: File) {
    const problem = fileProblem(file)
    setError(problem)
    if (problem) return
    setBusy(true)
    try {
      setPhotoUrl((await uploadPhoto(file)).photo_url)
    } catch (failure) {
      const { form, fields } = toFormErrors(failure)
      setError(form ?? fields.file)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mt-8 flex items-center gap-5">
      <Avatar name={profile.full_name} photoUrl={photoUrl} size="large" />
      <div>
        <label
          className={`${secondaryButton} inline-block cursor-pointer has-disabled:opacity-40 has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-brand`}
        >
          {busy ? 'Uploading' : photoUrl ? 'Change photo' : 'Add a photo'}
          <input
            type="file"
            accept="image/jpeg,image/png"
            disabled={busy}
            className="sr-only"
            onChange={(event) => {
              const file = event.target.files?.[0]
              // Cleared so that choosing the same file again still counts as a change.
              event.target.value = ''
              if (file) void upload(file)
            }}
          />
        </label>
        <p className="mt-2 text-sm text-neutral-600">Everyone can see this. JPEG or PNG, up to 5 MB.</p>
        {error && (
          <p role="alert" className="mt-1 text-sm text-red-700">
            {error}
          </p>
        )}
      </div>
    </div>
  )
}

function ProfileForm({ profile }: { profile: ProviderProfile }) {
  const { setFullName } = useAuth()
  const [saved, setSaved] = useState(false)
  // The ID was checked against this name, so the API refuses to change it.
  const nameIsFixed = ['pending', 'approved'].includes(profile.verification_status)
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
          disabled={nameIsFixed}
          hint={nameIsFixed ? 'Matches your ID, so it can no longer be changed' : undefined}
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
  )
}
