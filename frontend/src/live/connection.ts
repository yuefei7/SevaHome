import type { BookingStatus } from '../api/bookings'
import type { Message } from '../api/chat'
import { api } from '../api/client'
import type { Notice } from '../api/notifications'

export type LiveEvent =
  /** The connection opened, perhaps again. Anything may have changed before it did. */
  | { type: 'connected' }
  | { type: 'booking.created'; booking_id: string }
  | { type: 'booking.status_changed'; booking_id: string; status: BookingStatus }
  | { type: 'message.new'; message: Message; sender_name: string }
  | { type: 'message.read'; conversation_id: string; reader_id: string; read_at: string }
  | { type: 'notification.new'; notification: Notice }
  | { type: 'notification.read' }
  | { type: 'presence.changed'; user_id: string; online: boolean; last_seen_at: string | null }
  | { type: 'typing'; conversation_id: string }

type Outgoing = { type: 'ping' } | { type: 'typing'; conversation_id: string }

export interface LiveConnection {
  send: (message: Outgoing) => void
  close: () => void
}

const PING_EVERY = 30_000
const ANSWER_WITHIN = 10_000
const LONGEST_WAIT = 30_000

/** Keep one WebSocket open until `close` is called, connecting again whenever it drops. */
export function openLive(
  onEvent: (event: LiveEvent) => void,
  onLostChange: (lost: boolean) => void,
): LiveConnection {
  let socket: WebSocket | null = null
  let closed = false
  let failures = 0
  let retry: number | undefined
  let heartbeat: number | undefined
  let deadline: number | undefined

  async function connect() {
    retry = undefined
    let ticket: string
    try {
      ticket = (await api.post<{ ticket: string }>('/auth/ws-ticket')).data.ticket
    } catch {
      if (!closed) dropped()
      return
    }
    if (closed) return

    const url = new URL('/api/v1/ws', window.location.href)
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
    url.searchParams.set('ticket', ticket)
    socket = new WebSocket(url)
    socket.onopen = () => {
      failures = 0
      onLostChange(false)
      heartbeat = window.setInterval(ping, PING_EVERY)
      onEvent({ type: 'connected' })
    }
    socket.onmessage = ({ data }) => {
      const event = JSON.parse(data as string) as LiveEvent | { type: 'pong' }
      if (event.type === 'pong') {
        window.clearTimeout(deadline)
        deadline = undefined
      } else onEvent(event)
    }
    socket.onclose = dropped
  }

  function forget() {
    window.clearInterval(heartbeat)
    window.clearTimeout(deadline)
    deadline = undefined
    if (!socket) return
    socket.onopen = socket.onmessage = socket.onclose = null
    socket.close()
    socket = null
  }

  function dropped() {
    forget()
    failures += 1
    // One drop is usually over in a second, so only a second failure is worth showing.
    if (failures > 1) onLostChange(true)
    // The random part keeps everyone from returning at once after the server restarts.
    const wait = Math.min(LONGEST_WAIT, 500 * 2 ** failures) * (0.5 + Math.random() / 2)
    retry = window.setTimeout(connect, wait)
  }

  function send(message: Outgoing) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message))
  }

  /** Browsers do not notice a network that went away silently, so ask for an answer. */
  function ping() {
    if (socket?.readyState !== WebSocket.OPEN || deadline !== undefined) return
    send({ type: 'ping' })
    deadline = window.setTimeout(dropped, ANSWER_WITHIN)
  }

  /** After sleep or a lost network, do not wait for the next try. */
  function wake() {
    if (document.visibilityState === 'hidden') return
    if (retry !== undefined) {
      window.clearTimeout(retry)
      void connect()
    } else ping()
  }

  window.addEventListener('online', wake)
  document.addEventListener('visibilitychange', wake)
  void connect()

  return {
    send,
    close: () => {
      closed = true
      window.clearTimeout(retry)
      window.removeEventListener('online', wake)
      document.removeEventListener('visibilitychange', wake)
      forget()
    },
  }
}
