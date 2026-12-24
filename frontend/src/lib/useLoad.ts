import { useCallback, useEffect, useRef, useState } from 'react'

type State<T> = { status: 'loading' } | { status: 'error' } | { status: 'done'; data: T }

/** Load data when the page opens or `load` changes. Pass a stable function.
 *  `reload` starts over. `refresh` keeps showing the old data until the new data is here,
 *  and also if it cannot be loaded. `replace` shows data that came another way. */
export function useLoad<T>(load: () => Promise<T>) {
  const [state, setState] = useState<State<T>>({ status: 'loading' })
  // Only the latest request counts, whichever answers last.
  const latest = useRef(0)

  const refresh = useCallback(() => {
    const request = ++latest.current
    load().then(
      (data) => request === latest.current && setState({ status: 'done', data }),
      () =>
        request === latest.current &&
        setState((current) => (current.status === 'done' ? current : { status: 'error' })),
    )
  }, [load])

  const reload = useCallback(() => {
    setState({ status: 'loading' })
    refresh()
  }, [refresh])

  const replace = useCallback((data: T) => {
    latest.current += 1
    setState({ status: 'done', data })
  }, [])

  useEffect(() => {
    reload()
    return () => {
      latest.current += 1
    }
  }, [reload])

  return { state, reload, refresh, replace }
}
