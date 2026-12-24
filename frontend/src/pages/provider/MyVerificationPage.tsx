import { useState } from 'react'
import { Link } from 'react-router'
import { FieldProblem } from '../../api/errors'
import {
  DOCUMENT_TYPES,
  getMyVerification,
  submitVerification,
  type Verification,
} from '../../api/verification'
import {
  CheckboxField,
  ErrorMessage,
  LoadError,
  Loading,
  SelectField,
  SubmitButton,
  SuccessMessage,
  TextField,
} from '../../components/ui'
import { fileProblem } from '../../lib/files'
import { formatDate } from '../../lib/format'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'
import { useLiveEvents } from '../../live/LiveContext'

const inlineLink = 'font-semibold text-brand underline underline-offset-2'

export function MyVerificationPage() {
  const { state, reload, refresh } = useLoad(getMyVerification)
  useLiveEvents((event) => {
    if (event.type === 'notification.new' && event.notification.type.startsWith('id_')) refresh()
  })
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  return (
    <div className="mx-auto w-full max-w-xl px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight">ID check</h1>
      <Content key={`${state.data?.created_at} ${state.data?.status}`} latest={state.data} />
    </div>
  )
}

function Content({ latest: initial }: { latest: Verification | null }) {
  const [latest, setLatest] = useState(initial)

  if (latest?.status === 'approved') {
    return (
      <div className="mt-6">
        <SuccessMessage>Your ID has been checked and you are verified.</SuccessMessage>
        <p className="mt-4 text-neutral-700">
          Make sure your jobs have{' '}
          <Link to="/provider/services" className={inlineLink}>
            prices
          </Link>{' '}
          and that you have set your{' '}
          <Link to="/provider/availability" className={inlineLink}>
            working hours
          </Link>
          .
        </p>
      </div>
    )
  }
  if (latest?.status === 'pending') {
    return (
      <div role="status" className="mt-6 rounded-lg bg-lavender px-4 py-3.5">
        <p className="font-semibold">Your ID is being checked</p>
        <p className="mt-0.5 text-neutral-700">
          You sent your {DOCUMENT_TYPES[latest.document_type].toLowerCase()} on{' '}
          {formatDate(latest.created_at)}. The answer will appear on this page.
        </p>
        <p className="mt-3 text-neutral-700">
          While you wait, set your{' '}
          <Link to="/provider/services" className={inlineLink}>
            prices
          </Link>{' '}
          and{' '}
          <Link to="/provider/availability" className={inlineLink}>
            working hours
          </Link>
          . Customers cannot find you without prices.
        </p>
      </div>
    )
  }
  return (
    <>
      <p className="mt-2 text-neutral-600">
        Send one ID document for an administrator to check. Until it is approved, customers cannot
        find or book you.
      </p>
      {latest && (
        <div className="mt-6">
          <ErrorMessage>
            <span className="block font-semibold">Your last document was not accepted</span>
            <span className="whitespace-pre-line">{latest.note}</span>
          </ErrorMessage>
        </div>
      )}
      <SubmitForm onSent={setLatest} />
    </>
  )
}

function SubmitForm({ onSent }: { onSent: (verification: Verification) => void }) {
  const { errors, busy, onSubmit } = useForm(async (values, form) => {
    const file = form.get('file') as File
    const problem = fileProblem(file)
    if (problem) throw new FieldProblem('file', problem)
    onSent(await submitVerification(values.document_type!, form.has('consent'), file))
  })

  return (
    <form onSubmit={onSubmit} className="mt-8 space-y-5">
      {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
      <SelectField
        label="Document"
        name="document_type"
        required
        defaultValue=""
        error={errors.fields.document_type}
      >
        <option value="" disabled>
          Choose a document
        </option>
        {Object.entries(DOCUMENT_TYPES).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </SelectField>
      <TextField
        label="Photo or scan"
        name="file"
        type="file"
        accept="image/jpeg,image/png,application/pdf"
        required
        hint="JPEG, PNG or PDF, up to 5 MB. If it has two sides, put both in one file."
        error={errors.fields.file}
      />
      <CheckboxField
        name="consent"
        required
        label="I agree that Sewa Home may store this document and use it only to check who I am. Only administrators can open it."
        error={errors.fields.consent}
      />
      <SubmitButton busy={busy}>Send for checking</SubmitButton>
    </form>
  )
}
