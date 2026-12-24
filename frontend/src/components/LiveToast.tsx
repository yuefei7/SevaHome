import { X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router'
import type { User } from '../api/auth'
import { noticeLink, noticeText } from '../lib/notices'
import { useLiveEvents } from '../live/LiveContext'

const SHOW_FOR = 8_000

interface Toast {
  id: string
  text: string
  to: string
}

/** Says what just happened, unless the page that shows it is already open. It also stays
 *  under Messages or Notifications, so nothing is lost when it goes away. */
export function LiveToast({ user }: { user: User }) {
  const { pathname } = useLocation()
  const [toast, setToast] = useState<Toast | null>(null)

  useLiveEvents((event) => {
    let next: Toast
    if (event.type === 'notification.new') {
      const { notification } = event
      next = {
        id: notification.id,
        text: noticeText(notification),
        to: noticeLink(notification, user.role),
      }
    } else if (event.type === 'message.new' && event.message.sender_id !== user.id) {
      const { message, sender_name } = event
      next = {
        id: message.id,
        text: `${sender_name}: ${message.body}`,
        to: `/${user.role}/messages/${message.conversation_id}`,
      }
    } else return
    if (next.to !== pathname) setToast(next)
  })

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), SHOW_FOR)
    return () => window.clearTimeout(timer)
  }, [toast])

  return (
    <div
      role="status"
      className="pointer-events-none fixed inset-x-0 top-4 z-20 flex justify-center px-4 whitespace-normal sm:top-16 sm:justify-end sm:px-6"
    >
      {toast && toast.to !== pathname && (
        <div className="pointer-events-auto flex w-full max-w-sm items-start gap-2 rounded-lg bg-charcoal p-2 text-white shadow-lg">
          <Link
            to={toast.to}
            onClick={() => setToast(null)}
            className="min-w-0 flex-1 rounded-md px-2 py-1.5 hover:underline focus-visible:outline-white"
          >
            <span className="line-clamp-3 break-words">{toast.text}</span>
          </Link>
          <button
            type="button"
            aria-label="Close"
            onClick={() => setToast(null)}
            className="shrink-0 rounded-md p-2 hover:bg-white/15 focus-visible:outline-white"
          >
            <X className="size-5" aria-hidden />
          </button>
        </div>
      )}
    </div>
  )
}
