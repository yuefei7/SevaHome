import { useSyncExternalStore } from 'react'

function subscribe(onChange: () => void) {
  document.addEventListener('visibilitychange', onChange)
  return () => document.removeEventListener('visibilitychange', onChange)
}

/** Whether this browser tab is the one being looked at. */
export const useVisible = () =>
  useSyncExternalStore(subscribe, () => document.visibilityState === 'visible')
