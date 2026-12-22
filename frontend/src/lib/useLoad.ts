import { useCallback, useEffect, useState } from 'react'

type State<T> = { status: 'loading' } | { status: 'error' } | { status: 'done'; data: T }

/** Load data when the page opens or `load` changes. Pass a stable function. */
export function useLoad<T>(load: () => Promise<T>) {
  const [state, setState] = useState<State<T>>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let current = true
    setState({ status: 'loading' })
    load().then(
      (data) => current && setState({ status: 'done', data }),
      () => current && setState({ status: 'error' }),
    )
    return () => {
      current = false
    }
  }, [load, attempt])

  const reload = useCallback(() => setAttempt((n) => n + 1), [])
  return { state, reload }
}
