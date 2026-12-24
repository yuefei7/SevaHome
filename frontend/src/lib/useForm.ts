import { type FormEvent, useState } from 'react'
import { type FormErrors, toFormErrors } from '../api/errors'

const NO_ERRORS: FormErrors = { fields: {} }

/** Shared submit handling: busy state, API errors, and focus on the first bad field. */
export function useForm(
  submit: (values: Record<string, string>, form: FormData) => Promise<void>,
) {
  const [errors, setErrors] = useState(NO_ERRORS)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const values = Object.fromEntries(data) as Record<string, string>
    setBusy(true)
    setErrors(NO_ERRORS)
    try {
      await submit(values, data)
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
