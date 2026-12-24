import { Link, useNavigate, useSearchParams } from 'react-router'
import { resetPassword } from '../../api/auth'
import { useAuth } from '../../auth/AuthContext'
import { ErrorMessage, PasswordField, SubmitButton } from '../../components/ui'
import { useForm } from '../../lib/useForm'

export function ResetPasswordPage() {
  const { user, logOut } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const token = params.get('token')

  const { errors, busy, onSubmit } = useForm(async (values) => {
    await resetPassword(token!, values.password!)
    // The new password ended this account's sessions, so this browser starts afresh.
    // The password is already changed, so a failure here must not look like one.
    if (user) await logOut().catch(() => {})
    await navigate('/login', { replace: true, state: { passwordChanged: true } })
  })

  return (
    <div className="mx-auto w-full max-w-md px-4 py-12 sm:py-16">
      <h1 className="text-3xl font-bold tracking-tight">Choose a new password</h1>
      {token ? (
        <form onSubmit={onSubmit} className="mt-8 space-y-5">
          {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
          <PasswordField
            label="New password"
            name="password"
            autoComplete="new-password"
            required
            minLength={8}
            maxLength={128}
            hint="At least 8 characters"
            error={errors.fields.password}
          />
          <SubmitButton busy={busy}>Save the new password</SubmitButton>
        </form>
      ) : (
        <div className="mt-8">
          <ErrorMessage>This link is not complete. Open it again from the email.</ErrorMessage>
        </div>
      )}
      <p className="mt-6">
        <Link
          to="/forgot-password"
          className="font-semibold text-brand underline underline-offset-2"
        >
          Ask for a new link
        </Link>
      </p>
    </div>
  )
}
