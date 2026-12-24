import axios from 'axios'

export interface FormErrors {
  /** Message for the whole form. */
  form?: string
  /** Messages keyed by field name. */
  fields: Record<string, string>
}

interface FieldError {
  loc: (string | number)[]
  msg: string
}

/** A mistake found before asking the API, shown the same way as one it finds. */
export class FieldProblem extends Error {
  constructor(
    readonly field: string,
    message: string,
  ) {
    super(message)
  }
}

/** Turn any API failure into messages a form can show. */
export function toFormErrors(error: unknown): FormErrors {
  if (error instanceof FieldProblem) return { fields: { [error.field]: error.message } }
  if (!axios.isAxiosError(error)) throw error
  const detail: unknown = error.response?.data?.detail

  if (typeof detail === 'string') return { form: detail, fields: {} }
  if (Array.isArray(detail)) {
    const fields: Record<string, string> = {}
    for (const { loc, msg } of detail as FieldError[]) {
      fields[String(loc.at(-1))] ??= msg.replace(/^Value error, /, '')
    }
    return { fields }
  }
  return {
    form: 'We could not reach Sewa Home. Check your connection and try again.',
    fields: {},
  }
}
