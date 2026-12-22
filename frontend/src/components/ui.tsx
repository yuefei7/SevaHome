import { CircleAlert, CircleCheck, LoaderCircle } from 'lucide-react'
import { type ComponentProps, type ReactNode, useId } from 'react'

const control =
  'mt-1.5 block w-full rounded-lg border bg-white px-3.5 py-2.5 text-base transition-colors ' +
  'placeholder:text-neutral-500 focus:border-brand focus:outline-2 focus:outline-offset-0 ' +
  'focus:outline-brand/25 disabled:bg-neutral-100 disabled:text-neutral-600'

const borderFor = (error?: string) => (error ? 'border-red-600' : 'border-neutral-400')

interface FieldProps {
  label: string
  error?: string
  hint?: string
}

function FieldShell({
  label,
  error,
  hint,
  id,
  children,
}: FieldProps & { id: string; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      {children}
      {(error ?? hint) && (
        <p
          id={`${id}-note`}
          className={`mt-1.5 text-sm ${error ? 'text-red-700' : 'text-neutral-600'}`}
        >
          {error ?? hint}
        </p>
      )}
    </div>
  )
}

const describe = (id: string, { error, hint }: Pick<FieldProps, 'error' | 'hint'>) => ({
  id,
  'aria-invalid': error ? true : undefined,
  'aria-describedby': error || hint ? `${id}-note` : undefined,
})

export function TextField({ label, error, hint, ...props }: FieldProps & ComponentProps<'input'>) {
  const id = useId()
  return (
    <FieldShell {...{ label, error, hint, id }}>
      <input
        {...props}
        {...describe(id, { error, hint })}
        className={`${control} ${borderFor(error)}`}
      />
    </FieldShell>
  )
}

export function TextArea({
  label,
  error,
  hint,
  ...props
}: FieldProps & ComponentProps<'textarea'>) {
  const id = useId()
  return (
    <FieldShell {...{ label, error, hint, id }}>
      <textarea
        {...props}
        {...describe(id, { error, hint })}
        className={`${control} ${borderFor(error)}`}
      />
    </FieldShell>
  )
}

export function SelectField({
  label,
  error,
  hint,
  ...props
}: FieldProps & ComponentProps<'select'>) {
  const id = useId()
  return (
    <FieldShell {...{ label, error, hint, id }}>
      <select
        {...props}
        {...describe(id, { error, hint })}
        className={`${control} ${borderFor(error)}`}
      />
    </FieldShell>
  )
}

export function SubmitButton({ busy, children }: { busy: boolean; children: ReactNode }) {
  return (
    <button
      type="submit"
      disabled={busy}
      className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-brand px-5 py-3 font-semibold text-white transition-colors hover:bg-brand-dark disabled:opacity-70"
    >
      {busy && <LoaderCircle className="size-5 animate-spin" aria-hidden />}
      {children}
    </button>
  )
}

export function ErrorMessage({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="flex gap-2.5 rounded-lg bg-red-50 px-4 py-3 text-red-800">
      <CircleAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
      <span>{children}</span>
    </p>
  )
}

export function SuccessMessage({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="flex gap-2.5 rounded-lg bg-green-50 px-4 py-3 text-green-800">
      <CircleCheck className="mt-0.5 size-5 shrink-0" aria-hidden />
      <span>{children}</span>
    </p>
  )
}

export function Loading({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-3 py-20 text-neutral-600">
      <LoaderCircle className="size-6 animate-spin text-brand" aria-hidden />
      {label}
    </div>
  )
}

export function LoadError({ onRetry }: { onRetry: () => void }) {
  return (
    <div role="alert" className="mx-auto max-w-md px-4 py-20 text-center">
      <p className="text-lg font-semibold">We could not reach Sewa Home</p>
      <p className="mt-1 text-neutral-600">Check your connection and try again.</p>
      <button
        type="button"
        onClick={onRetry}
        className="mt-5 rounded-lg border border-neutral-400 px-5 py-2.5 font-semibold hover:bg-lavender"
      >
        Try again
      </button>
    </div>
  )
}
