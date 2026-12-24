import { useState } from 'react'
import { Link } from 'react-router'
import { forgotPassword } from '../../api/auth'
import { ErrorMessage, SubmitButton, SuccessMessage, TextField } from '../../components/ui'
import { useForm } from '../../lib/useForm'

export function ForgotPasswordPage() {
  const [sentTo, setSentTo] = useState<string>()
  const { errors, busy, onSubmit } = useForm(async (values) => {
    await forgotPassword(values.email!)
    setSentTo(values.email!)
  })

  return (
    <div className="mx-auto w-full max-w-md px-4 py-12 sm:py-16">
      <h1 className="text-3xl font-bold tracking-tight">Forgot your password?</h1>
      {sentTo ? (
        <div className="mt-8 space-y-5">
          <SuccessMessage>
            If {sentTo} has a customer or worker account, we have sent it a link for choosing a new
            password.
          </SuccessMessage>
          <p className="text-neutral-600">
            The link works for 30 minutes. If you cannot find the email, look in your spam folder.
          </p>
        </div>
      ) : (
        <>
          <p className="mt-3 text-neutral-600">
            Enter the email you signed up with, and we will send you a link for choosing a new password.
          </p>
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
            <SubmitButton busy={busy}>Send the link</SubmitButton>
          </form>
        </>
      )}
      <p className="mt-6">
        <Link to="/login" className="font-semibold text-brand underline underline-offset-2">
          Back to log in
        </Link>
      </p>
    </div>
  )
}
