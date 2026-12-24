import { useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router'
import { DISTRICTS, type District, registerCustomer, registerProvider } from '../../api/auth'
import { FieldProblem } from '../../api/errors'
import { listCategories } from '../../api/services'
import { useAuth } from '../../auth/AuthContext'
import {
  ErrorMessage,
  LoadError,
  Loading,
  SelectField,
  SubmitButton,
  TextField,
} from '../../components/ui'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

const ACCOUNT_TYPES = [
  { value: 'customer', title: 'I need help', note: 'Book someone for my home' },
  { value: 'provider', title: 'I want to work', note: 'Offer my services' },
] as const

const NO_JOBS = 'Choose at least one job'

export function RegisterPage() {
  const { signIn } = useAuth()
  const location = useLocation()
  const [params, setParams] = useSearchParams()
  const accountType = params.get('as') === 'provider' ? 'provider' : 'customer'

  const [jobs, setJobs] = useState<ReadonlySet<string>>(new Set())

  const { errors, busy, onSubmit } = useForm(async (values) => {
    if (accountType === 'provider' && jobs.size === 0) {
      throw new FieldProblem('category_ids', NO_JOBS)
    }
    const account = {
      full_name: values.full_name!,
      email: values.email!,
      phone: values.phone!,
      password: values.password!,
    }
    signIn(
      accountType === 'provider'
        ? await registerProvider({
            ...account,
            district: values.district as District,
            years_experience: Number(values.years_experience),
            category_ids: [...jobs],
          })
        : await registerCustomer(account),
    )
  })

  // Ticking a job answers this message, so it goes away at once.
  const jobsProblem = errors.fields.category_ids
  const jobsError = jobs.size > 0 && jobsProblem === NO_JOBS ? undefined : jobsProblem

  return (
    <div className="mx-auto w-full max-w-md px-4 py-12 sm:py-16">
      <h1 className="text-3xl font-bold tracking-tight">Create your account</h1>
      <form onSubmit={onSubmit} className="mt-8 space-y-5">
        <fieldset>
          <legend className="text-sm font-semibold">What brings you here?</legend>
          <div className="mt-2 grid grid-cols-2 gap-3">
            {ACCOUNT_TYPES.map(({ value, title, note }) => (
              <label
                key={value}
                className="cursor-pointer rounded-lg border border-neutral-400 p-3.5 has-checked:border-brand has-checked:bg-lavender has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-brand"
              >
                <input
                  type="radio"
                  name="account_type"
                  value={value}
                  checked={accountType === value}
                  onChange={() =>
                    setParams(value === 'provider' ? { as: value } : {}, {
                      replace: true,
                      state: location.state,
                    })
                  }
                  className="sr-only"
                />
                <span className="block font-semibold">{title}</span>
                <span className="mt-0.5 block text-sm text-neutral-600">{note}</span>
              </label>
            ))}
          </div>
        </fieldset>

        {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
        <TextField
          label="Full name"
          name="full_name"
          autoComplete="name"
          required
          minLength={2}
          maxLength={100}
          error={errors.fields.full_name}
        />
        <TextField
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          required
          error={errors.fields.email}
        />
        <TextField
          label="Mobile number"
          name="phone"
          type="tel"
          autoComplete="tel"
          required
          maxLength={30}
          hint="A Nepali number, such as 9841234567"
          error={errors.fields.phone}
        />
        {accountType === 'provider' && (
          <>
            <SelectField
              label="District you work in"
              name="district"
              required
              defaultValue=""
              error={errors.fields.district}
            >
              <option value="" disabled>
                Choose a district
              </option>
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
              defaultValue={0}
              error={errors.fields.years_experience}
            />
            <JobsField chosen={jobs} onChange={setJobs} error={jobsError} />
          </>
        )}
        <TextField
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
          maxLength={128}
          hint="At least 8 characters"
          error={errors.fields.password}
        />
        <SubmitButton busy={busy}>Create account</SubmitButton>
      </form>
      <p className="mt-6 text-neutral-600">
        Already have an account?{' '}
        <Link
          to="/login"
          state={location.state}
          className="font-semibold text-brand underline underline-offset-2"
        >
          Log in
        </Link>
      </p>
    </div>
  )
}

function JobsField({
  chosen,
  onChange,
  error,
}: {
  chosen: ReadonlySet<string>
  onChange: (chosen: ReadonlySet<string>) => void
  error?: string
}) {
  const { state, reload } = useLoad(listCategories)

  function toggle(id: string) {
    const next = new Set(chosen)
    if (!next.delete(id)) next.add(id)
    onChange(next)
  }

  return (
    <fieldset>
      <legend className="text-sm font-semibold">Which jobs are you interested in?</legend>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && (
        <div className="mt-2 flex flex-wrap gap-2">
          {state.data.map(({ id, name }) => (
            <label
              key={id}
              className="cursor-pointer rounded-lg border border-neutral-400 px-3 py-2 text-sm font-semibold has-checked:border-brand has-checked:bg-brand has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-brand"
            >
              <input
                type="checkbox"
                name="category_ids"
                checked={chosen.has(id)}
                onChange={() => toggle(id)}
                className="sr-only"
              />
              {name}
            </label>
          ))}
        </div>
      )}
      <p
        role={error ? 'alert' : undefined}
        className={`mt-2 text-sm ${error ? 'text-red-700' : 'text-neutral-600'}`}
      >
        {error ?? 'Choose one or more. You set your prices after signing up.'}
      </p>
    </fieldset>
  )
}
