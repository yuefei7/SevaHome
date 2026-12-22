import { type FormEvent, useState } from 'react'
import { type FormErrors, toFormErrors } from '../api/errors'

const NO_ERRORS: FormErrors = { fields: {} }

/** Shared submit handling: busy state, API errors, and focus on the first bad field. */
export function useForm(submit: (values: Record<string, string>) => Promise<void>) {
  const [errors, setErrors] = useState(NO_ERRORS)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const values = Object.fromEntries(new FormData(form)) as Record<string, string>
    setBusy(true)
    setErrors(NO_ERRORS)
    try {
      await submit(values)
    } catch (error) {
      const next = toFormErrors(error)
      setErrors(next)
      const firstBad = [...form.elements].find(
        (element) => (element as HTMLInputElement).name in next.fields,
      )
      ;(firstBad as HTMLElement | undefined)?.focus()
    } finally {
      setBusy(false)
    }
  }

  return { errors, busy, onSubmit }
}
