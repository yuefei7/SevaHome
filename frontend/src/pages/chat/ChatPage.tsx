import { SendHorizontal } from 'lucide-react'
import {
  Fragment,
  type KeyboardEvent,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from 'react'
import { Link, useParams } from 'react-router'
import {
  type Conversation,
  getConversation,
  listMessages,
  markMessagesRead,
  type Message,
  type MessagePage,
  sendMessage,
} from '../../api/chat'
import { nullIfMissing, toFormErrors } from '../../api/errors'
import { useAuth } from '../../auth/AuthContext'
import { Avatar } from '../../components/Avatar'
import { ErrorMessage, LoadError, Loading, secondaryButton } from '../../components/ui'
import { formatDay, formatTime } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'
import { useVisible } from '../../lib/useVisible'
import { useLive, useLiveEvents } from '../../live/LiveContext'
import { STATUS_LABELS } from '../bookings/StatusBadge'

const TYPING_SHOWN_FOR = 4_000
const TYPING_SENT_EVERY = 2_000

export function ChatPage() {
  const { id } = useParams()
  const load = useCallback(
    () => nullIfMissing(Promise.all([getConversation(id!), listMessages(id!)])),
    [id],
  )
  const { state, reload } = useLoad(load)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  if (!state.data) {
    return (
      <div className="mx-auto max-w-md px-4 py-20 text-center">
        <h1 className="text-3xl font-bold tracking-tight">Chat not found</h1>
        <Link
          to=".."
          relative="path"
          className="mt-4 inline-block font-semibold text-brand underline underline-offset-2"
        >
          See your messages
        </Link>
      </div>
    )
  }
  const [conversation, page] = state.data
  return <Chat key={conversation.id} initial={conversation} firstPage={page} />
}

/** Put the latest page after what is already shown. If the two do not meet, messages in
 *  between are missing, so start again from the page. */
function withLatest(current: MessagePage, page: MessagePage): MessagePage {
  const first = page.items[0]
  const meets = current.items.findIndex((message) => message.id === first?.id)
  const last = page.items.at(-1)
  const ids = new Set(page.items.map((message) => message.id))
  // These arrived live while the page was on its way.
  const newer = current.items.filter(
    ({ id, created_at }) =>
      !ids.has(id) && (!last || new Date(created_at) > new Date(last.created_at)),
  )
  return {
    items: [...current.items.slice(0, Math.max(meets, 0)), ...page.items, ...newer],
    has_earlier: meets < 0 ? page.has_earlier : current.has_earlier,
  }
}

function Chat({ initial, firstPage }: { initial: Conversation; firstPage: MessagePage }) {
  const { id } = initial
  const me = useAuth().user!
  const { lost } = useLive()
  const visible = useVisible()
  const [conversation, setConversation] = useState(initial)
  const [page, setPage] = useState(firstPage)
  const [typingUntil, setTypingUntil] = useState(0)
  const { items } = page

  const add = (message: Message) =>
    setPage((current) =>
      current.items.some((item) => item.id === message.id)
        ? current
        : { ...current, items: [...current.items, message] },
    )
  const markRead = (mine: boolean, read_at: string) =>
    setPage((current) => ({
      ...current,
      items: current.items.map((item) =>
        (item.sender_id === me.id) === mine && !item.read_at ? { ...item, read_at } : item,
      ),
    }))
  // If one of these fails, the next event or connection tries again.
  const refreshConversation = () => getConversation(id).then(setConversation, () => {})
  const refreshMessages = () =>
    listMessages(id).then(
      (latest) => setPage((current) => withLatest(current, latest)),
      () => {},
    )

  useLiveEvents((event) => {
    switch (event.type) {
      case 'connected':
        void refreshConversation()
        void refreshMessages()
        break
      case 'presence.changed':
        void refreshConversation()
        break
      case 'booking.status_changed':
        if (event.booking_id === conversation.booking_id) void refreshConversation()
        break
      case 'message.new':
        if (event.message.conversation_id !== id) break
        add(event.message)
        if (event.message.sender_id !== me.id) setTypingUntil(0)
        break
      case 'message.read':
        if (event.conversation_id === id) markRead(event.reader_id !== me.id, event.read_at)
        break
      case 'typing':
        if (event.conversation_id === id) setTypingUntil(Date.now() + TYPING_SHOWN_FOR)
        break
    }
  })

  useEffect(() => {
    if (!typingUntil) return
    const timer = window.setTimeout(() => setTypingUntil(0), typingUntil - Date.now())
    return () => window.clearTimeout(timer)
  }, [typingUntil])

  // Messages count as seen only while someone is looking at them.
  const lastUnread = items.findLast((item) => item.sender_id !== me.id && !item.read_at)?.id
  useEffect(() => {
    if (!visible || !lastUnread) return
    markMessagesRead(id).then(
      () => markRead(false, new Date().toISOString()),
      () => {},
    )
  }, [visible, lastUnread, id])

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-4 sm:px-6">
      <ChatHeader conversation={conversation} />
      <Messages page={page} me={me.id} onEarlier={setPage} />
      <div className="sticky bottom-0 bg-white pb-4">
        <p role="status" className="h-6 truncate text-sm text-neutral-600">
          {lost
            ? 'No connection. New messages will appear when it is back.'
            : typingUntil > 0 && `${conversation.other_name} is typing`}
        </p>
        {conversation.can_send ? (
          <Composer conversationId={id} onSent={add} onRefused={refreshConversation} />
        ) : (
          <p className="rounded-lg bg-neutral-100 px-4 py-3 text-neutral-700">
            This booking has ended, so its chat is closed.
          </p>
        )}
      </div>
    </div>
  )
}

function ChatHeader({ conversation }: { conversation: Conversation }) {
  const { other_name, other_online, other_last_seen_at } = conversation
  return (
    <div className="sticky top-0 z-10 flex items-center gap-3 border-b border-neutral-200 bg-white py-3">
      <Avatar
        name={other_name}
        photoUrl={conversation.other_photo_url}
        online={other_online}
        size="tiny"
      />
      <div className="min-w-0 flex-1">
        <h1 className="truncate text-xl font-bold tracking-tight">{other_name}</h1>
        <p className="truncate text-sm text-neutral-600">
          {other_online
            ? 'Online'
            : other_last_seen_at
              ? `Last online ${formatDay(other_last_seen_at)}, ${formatTime(other_last_seen_at)}`
              : `${conversation.category_name}, ${STATUS_LABELS[conversation.booking_status].toLowerCase()}`}
        </p>
      </div>
      <Link
        to={`../../bookings/${conversation.booking_id}`}
        relative="path"
        className="shrink-0 font-semibold text-brand underline underline-offset-2"
      >
        See booking
      </Link>
    </div>
  )
}

const pageBottom = () => document.documentElement.scrollHeight - window.innerHeight

function Messages({
  page,
  me,
  onEarlier,
}: {
  page: MessagePage
  me: string
  onEarlier: (change: (current: MessagePage) => MessagePage) => void
}) {
  const { items, has_earlier } = page
  const [loading, setLoading] = useState(false)
  const [failed, setFailed] = useState(false)
  const atBottom = useRef(true)
  // Height below the top message, kept while earlier ones are added above it.
  const heightBefore = useRef<number>(null)
  const first = items[0]?.id
  const last = items.at(-1)
  const lastSeen = last?.sender_id === me && last.read_at

  useEffect(() => {
    const onScroll = () => {
      atBottom.current = pageBottom() - window.scrollY < 80
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  // Follow the conversation, but leave someone alone who is reading further up.
  useLayoutEffect(() => {
    if (atBottom.current || last?.sender_id === me) window.scrollTo(0, pageBottom())
  }, [last?.id, last?.sender_id, me, lastSeen])

  useLayoutEffect(() => {
    if (heightBefore.current === null) return
    window.scrollTo(0, document.documentElement.scrollHeight - heightBefore.current)
    heightBefore.current = null
  }, [first])

  async function loadEarlier() {
    if (!first) return
    setLoading(true)
    setFailed(false)
    try {
      const earlier = await listMessages(items[0]!.conversation_id, first)
      heightBefore.current = document.documentElement.scrollHeight - window.scrollY
      onEarlier((current) =>
        // Skipped if the list was replaced in the meantime.
        current.items[0]?.id === first
          ? { items: [...earlier.items, ...current.items], has_earlier: earlier.has_earlier }
          : current,
      )
    } catch {
      setFailed(true)
    } finally {
      setLoading(false)
    }
  }

  if (items.length === 0) {
    return (
      <div className="grid flex-1 place-items-center py-16 text-center">
        <p className="text-neutral-600">No messages yet. Write the first one below.</p>
      </div>
    )
  }
  return (
    <div className="flex flex-1 flex-col justify-end py-4">
      {has_earlier && (
        <div className="pb-4 text-center">
          <button
            type="button"
            className={secondaryButton}
            disabled={loading}
            onClick={() => void loadEarlier()}
          >
            {loading ? 'Loading' : 'Show earlier messages'}
          </button>
          {failed && (
            <p role="alert" className="mt-2 text-sm text-red-700">
              They could not be loaded. Try again.
            </p>
          )}
        </div>
      )}
      <ol aria-label="Messages" aria-live="polite" className="flex flex-col gap-2">
        {items.map((message, index) => {
          const mine = message.sender_id === me
          const day = formatDay(message.created_at)
          const before = items[index - 1]
          return (
            <Fragment key={message.id}>
              {(!before || formatDay(before.created_at) !== day) && (
                <li className="py-2 text-center text-sm font-semibold text-neutral-600">{day}</li>
              )}
              <li className={`max-w-[85%] sm:max-w-md ${mine ? 'self-end' : 'self-start'}`}>
                <p
                  className={`w-fit rounded-2xl px-4 py-2 break-words whitespace-pre-line [overflow-wrap:anywhere] ${mine ? 'ml-auto bg-brand text-white' : 'bg-neutral-100'}`}
                >
                  <span className="sr-only">{mine ? 'You: ' : 'They: '}</span>
                  {message.body}
                </p>
                <p className={`mt-0.5 px-1 text-xs text-neutral-600 ${mine ? 'text-right' : ''}`}>
                  {formatTime(message.created_at)}
                  {message === last && lastSeen && ', seen'}
                </p>
              </li>
            </Fragment>
          )
        })}
      </ol>
    </div>
  )
}

function Composer({
  conversationId,
  onSent,
  onRefused,
}: {
  conversationId: string
  onSent: (message: Message) => void
  onRefused: () => void
}) {
  const { sendTyping } = useLive()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const lastTyping = useRef(0)
  const box = useRef<HTMLTextAreaElement>(null)

  async function send() {
    const body = text.trim()
    if (!body || busy) return
    setBusy(true)
    setError(undefined)
    setText('')
    lastTyping.current = 0
    try {
      onSent(await sendMessage(conversationId, body))
    } catch (failure) {
      const { form, fields } = toFormErrors(failure)
      setError(form ?? fields.body)
      // Keep both the message and anything written since.
      setText((since) => (since ? `${body}\n${since}` : body))
      onRefused()
    } finally {
      setBusy(false)
      box.current?.focus()
    }
  }

  function onKeyDown(event: KeyboardEvent) {
    // Phones have no Shift key to hold, so there Enter always starts a new line.
    const hasKeyboard = window.matchMedia('(pointer: fine)').matches
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing || !hasKeyboard)
      return
    event.preventDefault()
    void send()
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        void send()
      }}
    >
      {error && (
        <div className="mb-3">
          <ErrorMessage>{error}</ErrorMessage>
        </div>
      )}
      <div className="flex items-end gap-2">
        <textarea
          ref={box}
          aria-label="Message"
          placeholder="Write a message"
          rows={1}
          maxLength={1000}
          value={text}
          onChange={(event) => {
            setText(event.target.value)
            if (event.target.value && Date.now() - lastTyping.current > TYPING_SENT_EVERY) {
              lastTyping.current = Date.now()
              sendTyping(conversationId)
            }
          }}
          onKeyDown={onKeyDown}
          className="field-sizing-content max-h-40 min-h-12 min-w-0 flex-1 resize-none rounded-lg border border-neutral-400 px-3.5 py-2.5 placeholder:text-neutral-500 focus:border-brand focus:outline-2 focus:outline-offset-0 focus:outline-brand/25"
        />
        <button
          type="submit"
          aria-label="Send"
          disabled={busy || !text.trim()}
          className="grid size-12 shrink-0 place-items-center rounded-lg bg-brand text-white hover:bg-brand-dark disabled:opacity-40"
        >
          <SendHorizontal className="size-5" aria-hidden />
        </button>
      </div>
    </form>
  )
}
