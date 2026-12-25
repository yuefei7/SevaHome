import { api } from './client'

export type PaymentMethod = 'cash' | 'esewa' | 'test'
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
  esewa: 'eSewa (test)',
  test: 'Test payment',
}

/** Beginning a payment. `form` takes the customer to eSewa, and is null for other methods. */
export interface PaymentStarted extends Payment {
  form: { url: string; fields: Record<string, string> } | null
}

export const initiatePayment = async (bookingId: string, method: PaymentMethod) =>
  (await api.post<PaymentStarted>(`/payments/${bookingId}/initiate`, { method })).data
/** Has the server ask eSewa whether the payment went through. */
export const checkEsewaPayment = async (paymentId: string) =>
  (await api.post<Payment>(`/payments/esewa/${encodeURIComponent(paymentId)}/check`)).data
export const finishTestPayment = (paymentId: string, succeed: boolean) =>
  api.post(`/payments/test/${encodeURIComponent(paymentId)}/finish`, { succeed })
