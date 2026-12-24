import type { BookingStatus } from './bookings'
import { api } from './client'

export interface Message {
  id: string
  conversation_id: string
  sender_id: string
  body: string
  created_at: string
  /** When the other side saw it. */
  read_at: string | null
}

export interface Conversation {
  id: string
  booking_id: string
  booking_status: BookingStatus
  category_name: string
  start: string
  other_name: string
  other_photo_url: string | null
  /** False once the booking has ended. */
  can_send: boolean
  other_online: boolean
  other_last_seen_at: string | null
}

export interface ConversationSummary extends Conversation {
  last_message: Message
  unread: number
}

/** Oldest first. */
export interface MessagePage {
  items: Message[]
  has_earlier: boolean
}

const path = (id: string) => `/conversations/${encodeURIComponent(id)}`

export const listConversations = async (params: { limit: number; offset: number }) =>
  (await api.get<{ items: ConversationSummary[]; total: number }>('/conversations', { params }))
    .data
export const getConversation = async (id: string) => (await api.get<Conversation>(path(id))).data
/** The latest messages, or those just before the given one. */
export const listMessages = async (id: string, before?: string) =>
  (await api.get<MessagePage>(`${path(id)}/messages`, { params: { before } })).data
export const sendMessage = async (id: string, body: string) =>
  (await api.post<Message>(`${path(id)}/messages`, { body })).data
export const markMessagesRead = (id: string) => api.post(`${path(id)}/read`)
