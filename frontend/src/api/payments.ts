import { api } from './client'

export type PaymentMethod = 'cash' | 'test'
export type PaymentStatus = 'pending' | 'paid' | 'failed' | 'cancelled' | 'refunded'

export interface Payment {
  id: string
  method: PaymentMethod
  amount_paisa: number
  status: PaymentStatus
  /** The reference of an online payment. Null for cash. */
  gateway_ref: string | null
  verified_at: string | null
}

export const PAYMENT_METHODS: Record<PaymentMethod, string> = {
  cash: 'Cash',
  test: 'Test payment',
}

export const initiatePayment = async (bookingId: string, method: PaymentMethod) =>
  (await api.post<Payment>(`/payments/${bookingId}/initiate`, { method })).data
export const finishTestPayment = (paymentId: string, succeed: boolean) =>
  api.post(`/payments/test/${encodeURIComponent(paymentId)}/finish`, { succeed })
