import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useEffectEvent,
  useMemo,
  useRef,
  useState,
} from 'react'
import { useAuth } from '../auth/AuthContext'
import { type LiveConnection, type LiveEvent, openLive } from './connection'

type Listener = (event: LiveEvent) => void

interface LiveValue {
  /** True while updates cannot arrive because the connection keeps failing. */
  lost: boolean
  sendTyping: (conversationId: string) => void
  subscribe: (listener: Listener) => () => void
}

const LiveContext = createContext<LiveValue | null>(null)

/** One connection for the whole site while a customer or worker is signed in. */
export function LiveProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  const userId = user && user.role !== 'admin' ? user.id : null
  const [lost, setLost] = useState(false)
  const listeners = useRef(new Set<Listener>())
  const connection = useRef<LiveConnection>(null)

  useEffect(() => {
    if (!userId) return
    const opened = openLive((event) => {
      for (const listener of listeners.current) listener(event)
    }, setLost)
    connection.current = opened
    return () => {
      opened.close()
      connection.current = null
      setLost(false)
    }
  }, [userId])

  const subscribe = useCallback((listener: Listener) => {
    listeners.current.add(listener)
    return () => void listeners.current.delete(listener)
  }, [])
  const sendTyping = useCallback((conversation_id: string) => {
    connection.current?.send({ type: 'typing', conversation_id })
  }, [])
  const value = useMemo(() => ({ lost, sendTyping, subscribe }), [lost, sendTyping, subscribe])

  return <LiveContext value={value}>{children}</LiveContext>
}

export function useLive(): LiveValue {
  const value = useContext(LiveContext)
  if (!value) throw new Error('useLive must be used inside LiveProvider')
  return value
}

/** Call `onEvent` for every live event while this component is on the page. */
export function useLiveEvents(onEvent: Listener) {
  const { subscribe } = useLive()
  const listener = useEffectEvent(onEvent)
  useEffect(() => subscribe((event) => listener(event)), [subscribe])
}
