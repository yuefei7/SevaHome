import { Link, useLocation } from 'react-router'
import { login } from '../../api/auth'
import { useAuth } from '../../auth/AuthContext'
import { ErrorMessage, SubmitButton, TextField } from '../../components/ui'
import { useForm } from '../../lib/useForm'

export function LoginPage() {
  const { signIn } = useAuth()
  const location = useLocation()
  const { errors, busy, onSubmit } = useForm(async (values) => {
    signIn(await login(values.email!, values.password!))
  })

  return (
    <div className="mx-auto w-full max-w-md px-4 py-12 sm:py-16">
      <h1 className="text-3xl font-bold tracking-tight">Log in</h1>
      <form onSubmit={onSubmit} className="mt-8 space-y-5">
        {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
        <TextField
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          required
          error={errors.fields.email}
        />
        <TextField
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          maxLength={128}
          error={errors.fields.password}
        />
        <SubmitButton busy={busy}>Log in</SubmitButton>
      </form>
      <p className="mt-6 text-neutral-600">
        New to Sewa Home?{' '}
        <Link
          to="/register"
          state={location.state}
          className="font-semibold text-brand underline underline-offset-2"
        >
          Create an account
        </Link>
      </p>
    </div>
  )
}
