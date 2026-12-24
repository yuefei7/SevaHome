import { ChevronDown, CircleAlert, CircleCheck, LoaderCircle } from 'lucide-react'
import { type ComponentProps, type ReactNode, useEffect, useId, useRef, useState } from 'react'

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

function GlassesIcon({ crossedOut }: { crossedOut: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="size-6"
      aria-hidden
    >
      <circle cx="6.5" cy="14" r="3.5" />
      <circle cx="17.5" cy="14" r="3.5" />
      <path d="M10 14c1-1.3 3-1.3 4 0M3 13l2-6M21 13l-2-6" />
      {crossedOut && <path d="M4 4l16 16" />}
    </svg>
  )
}

/** A password box with a button that shows what was typed. */
export function PasswordField({
  label,
  error,
  hint,
  ...props
}: FieldProps & Omit<ComponentProps<'input'>, 'type'>) {
  const id = useId()
  const [visible, setVisible] = useState(false)
  return (
    <FieldShell {...{ label, error, hint, id }}>
      <div className="relative">
        <input
          {...props}
          {...describe(id, { error, hint })}
          type={visible ? 'text' : 'password'}
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          className={`${control} ${borderFor(error)} pr-12`}
        />
        <button
          type="button"
          aria-label={visible ? 'Hide password' : 'Show password'}
          aria-controls={id}
          onClick={() => setVisible(!visible)}
          className="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-r-lg text-neutral-600 hover:text-brand"
        >
          <GlassesIcon crossedOut={visible} />
        </button>
      </div>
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

/** A dropdown that lets people tick more than one option. */
export function MultiSelectField({
  label,
  error,
  hint,
  name,
  placeholder,
  options,
  chosen,
  onChange,
}: FieldProps & {
  name: string
  placeholder: string
  options: { value: string; label: string }[]
  chosen: ReadonlySet<string>
  onChange: (chosen: ReadonlySet<string>) => void
}) {
  const id = useId()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)

  // Close when the person clicks or tabs to something else on the page.
  useEffect(() => {
    if (!open) return
    const closeIfOutside = (event: Event) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', closeIfOutside)
    document.addEventListener('focusin', closeIfOutside)
    return () => {
      document.removeEventListener('pointerdown', closeIfOutside)
      document.removeEventListener('focusin', closeIfOutside)
    }
  }, [open])

  function toggle(value: string) {
    const next = new Set(chosen)
    if (!next.delete(value)) next.add(value)
    onChange(next)
  }

  const chosenLabels = options.filter(({ value }) => chosen.has(value)).map(({ label }) => label)
  const summary = chosenLabels.join(', ') || placeholder
  return (
    <FieldShell {...{ label, error, hint, id }}>
      <div
        ref={box}
        className="relative"
        onKeyDown={(event) => {
          if (event.key === 'Escape' && open) {
            setOpen(false)
            button.current?.focus()
          }
        }}
      >
        <button
          ref={button}
          type="button"
          name={name}
          aria-label={`${label} ${summary}`}
          aria-expanded={open}
          aria-controls={`${id}-options`}
          aria-describedby={error || hint ? `${id}-note` : undefined}
          id={id}
          onClick={() => setOpen(!open)}
          className={`${control} ${borderFor(error)} flex items-center justify-between gap-3 text-left`}
        >
          <span>{summary}</span>
          <ChevronDown
            className={`size-5 shrink-0 transition-transform ${open ? 'rotate-180' : ''}`}
            aria-hidden
          />
        </button>
        <div
          id={`${id}-options`}
          role="group"
          aria-label={label}
          hidden={!open}
          className="absolute inset-x-0 top-full z-10 mt-1 max-h-72 overflow-y-auto rounded-lg border border-neutral-400 bg-white py-1 shadow-lg"
        >
          {options.map((option) => (
            <label
              key={option.value}
              className="flex cursor-pointer items-center gap-3 px-3.5 py-2.5 hover:bg-lavender has-focus-visible:bg-lavender"
            >
              <input
                type="checkbox"
                checked={chosen.has(option.value)}
                onChange={() => toggle(option.value)}
                className="size-4.5 shrink-0 accent-brand"
              />
              {option.label}
            </label>
          ))}
        </div>
      </div>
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

export function CheckboxField({
  label,
  error,
  ...props
}: Omit<FieldProps, 'hint'> & ComponentProps<'input'>) {
  const id = useId()
  return (
    <div>
      <label className="flex gap-3">
        <input
          {...props}
          {...describe(id, { error })}
          type="checkbox"
          className="mt-1 size-4.5 shrink-0 accent-brand"
        />
        <span>{label}</span>
      </label>
      {error && (
        <p id={`${id}-note`} className="mt-1.5 text-sm text-red-700">
          {error}
        </p>
      )}
    </div>
  )
}

export const secondaryButton =
  'rounded-lg border border-neutral-400 px-4 py-2 font-semibold hover:bg-lavender disabled:opacity-40'

export function FilterButton({
  active,
  onClick,
  children,
}: {
  active: boolean
  onClick: () => void
  children: ReactNode
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className="rounded-lg border border-neutral-400 px-4 py-2 font-semibold hover:bg-lavender aria-pressed:border-brand aria-pressed:bg-brand aria-pressed:text-white"
    >
      {children}
    </button>
  )
}

/** Previous and Next for a list that is loaded one page at a time. */
export function Pager({
  offset,
  pageSize,
  shown,
  total,
  onChange,
}: {
  offset: number
  pageSize: number
  shown: number
  total: number
  onChange: (offset: number) => void
}) {
  if (total <= pageSize) return null
  return (
    <div className="mt-6 flex items-center gap-4">
      <button
        type="button"
        className={secondaryButton}
        disabled={offset === 0}
        onClick={() => onChange(offset - pageSize)}
      >
        Previous
      </button>
      <span className="tabular-nums">
        {offset + 1} to {offset + shown} of {total}
      </span>
      <button
        type="button"
        className={secondaryButton}
        disabled={offset + pageSize >= total}
        onClick={() => onChange(offset + pageSize)}
      >
        Next
      </button>
    </div>
  )
}

export function CountBadge({ count, label }: { count: number; label: string }) {
  return (
    <span className="grid h-5 min-w-5 place-items-center rounded-full bg-brand px-1.5 text-xs font-bold text-white tabular-nums">
      <span>
        {count > 99 ? '99+' : count}
        <span className="sr-only"> {label}</span>
      </span>
    </span>
  )
}
