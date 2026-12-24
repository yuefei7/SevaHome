import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'
import { type ConversationSummary, listConversations } from '../../api/chat'
import { useAuth } from '../../auth/AuthContext'
import { Avatar } from '../../components/Avatar'
import { CountBadge, LoadError, Loading, Pager } from '../../components/ui'
import { formatDate, formatDay, formatTime } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'
import { useLiveEvents } from '../../live/LiveContext'

const PAGE_SIZE = 20

export function ConversationsPage() {
  const [params, setParams] = useSearchParams()
  const page = Math.max(1, Math.trunc(Number(params.get('page'))) || 1)
  const offset = (page - 1) * PAGE_SIZE
  const load = useCallback(() => listConversations({ limit: PAGE_SIZE, offset }), [offset])
  const { state, reload, refresh } = useLoad(load)

  useLiveEvents(({ type }) => {
    if (['connected', 'message.new', 'message.read', 'presence.changed'].includes(type)) refresh()
  })

  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Messages</h1>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.items.length === 0 && (
        <div className="py-16 text-center">
          <p className="text-lg font-semibold">No messages</p>
          <p className="mt-1 text-neutral-600">
            Every booking has its own chat. Open a booking to write the first message.
          </p>
          <Link
            to="../bookings"
            relative="path"
            className="mt-3 inline-block font-semibold text-brand underline underline-offset-2"
          >
            See your bookings
          </Link>
        </div>
      )}
      {state.status === 'done' && state.data.items.length > 0 && (
        <>
          <ul className="mt-6 divide-y divide-neutral-200 border-y border-neutral-200">
            {state.data.items.map((chat) => (
              <Row key={chat.id} chat={chat} />
            ))}
          </ul>
          <Pager
            offset={offset}
            pageSize={PAGE_SIZE}
            shown={state.data.items.length}
            total={state.data.total}
            onChange={(next) => setParams({ page: String(next / PAGE_SIZE + 1) })}
          />
        </>
      )}
    </div>
  )
}

function Row({ chat }: { chat: ConversationSummary }) {
  const { user } = useAuth()
  const { last_message, unread } = chat
  const today = formatDate(last_message.created_at) === formatDate(new Date().toISOString())
  return (
    <li>
      <Link
        to={chat.id}
        className="flex items-center gap-4 py-4 -outline-offset-2 hover:bg-neutral-50 sm:px-3"
      >
        <Avatar name={chat.other_name} photoUrl={chat.other_photo_url} online={chat.other_online} />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-lg font-semibold">{chat.other_name}</span>
          <span className="block truncate text-sm text-neutral-600">
            {chat.category_name}, {formatDay(chat.start)}
          </span>
          <span className={`mt-0.5 block truncate ${unread ? 'font-semibold' : ''}`}>
            {last_message.sender_id === user?.id && 'You: '}
            {last_message.body}
          </span>
        </span>
        <span className="flex shrink-0 flex-col items-end gap-1.5 text-right text-sm text-neutral-600">
          <span>{today ? formatTime(last_message.created_at) : formatDate(last_message.created_at)}</span>
          {unread > 0 && <CountBadge count={unread} label="new" />}
        </span>
      </Link>
    </li>
  )
}
