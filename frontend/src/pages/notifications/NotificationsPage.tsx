import { useCallback, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import {
  listNotifications,
  type Notification,
  readAllNotifications,
  readNotification,
} from '../../api/notifications'
import { useAuth } from '../../auth/AuthContext'
import { ErrorMessage, LoadError, Loading, Pager, secondaryButton } from '../../components/ui'
import { formatDay, formatTime } from '../../lib/format'
import { noticeLink, noticeText } from '../../lib/notices'
import { useLoad } from '../../lib/useLoad'
import { useLiveEvents } from '../../live/LiveContext'

const PAGE_SIZE = 20

export function NotificationsPage() {
  const role = useAuth().user!.role
  const [params, setParams] = useSearchParams()
  const page = Math.max(1, Math.trunc(Number(params.get('page'))) || 1)
  const offset = (page - 1) * PAGE_SIZE
  const load = useCallback(() => listNotifications({ limit: PAGE_SIZE, offset }), [offset])
  const { state, reload, refresh } = useLoad(load)
  const [failed, setFailed] = useState(false)

  useLiveEvents(({ type }) => {
    if (['connected', 'notification.new', 'notification.read'].includes(type)) refresh()
  })

  async function readAll() {
    setFailed(false)
    try {
      await readAllNotifications()
      refresh()
    } catch {
      setFailed(true)
    }
  }

  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-12 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-bold tracking-tight">Notifications</h1>
        {state.status === 'done' && state.data.items.some((item) => !item.read_at) && (
          <button type="button" className={secondaryButton} onClick={() => void readAll()}>
            Mark all as read
          </button>
        )}
      </div>
      {failed && (
        <div className="mt-6">
          <ErrorMessage>They could not be marked as read. Try again.</ErrorMessage>
        </div>
      )}
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.items.length === 0 && (
        <div className="py-16 text-center">
          <p className="text-lg font-semibold">No notifications</p>
          <p className="mt-1 text-neutral-600">Changes to your bookings appear here.</p>
        </div>
      )}
      {state.status === 'done' && state.data.items.length > 0 && (
        <>
          <ul className="mt-6 divide-y divide-neutral-200 border-y border-neutral-200">
            {state.data.items.map((item) => (
              <Row key={item.id} item={item} to={noticeLink(item, role)} />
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

function Row({ item, to }: { item: Notification; to: string }) {
  return (
    <li>
      <Link
        to={to}
        // Nothing depends on this working: the page it opens shows the same news.
        onClick={() => void readNotification(item.id).catch(() => {})}
        className="flex gap-3 py-4 -outline-offset-2 hover:bg-neutral-50 sm:px-3"
      >
        <span
          className={`mt-2 size-2.5 shrink-0 rounded-full ${item.read_at ? '' : 'bg-brand'}`}
          aria-hidden
        />
        <span className="min-w-0">
          <span className={`block break-words ${item.read_at ? '' : 'font-semibold'}`}>
            {!item.read_at && <span className="sr-only">New: </span>}
            {noticeText(item)}
          </span>
          <span className="mt-0.5 block text-sm text-neutral-600">
            {formatDay(item.created_at)}, {formatTime(item.created_at)}
          </span>
        </span>
      </Link>
    </li>
  )
}
