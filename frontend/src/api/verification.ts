import { api } from './client'

export const DOCUMENT_TYPES = {
  citizenship: 'Citizenship certificate',
  national_id: 'National ID card',
  passport: 'Passport',
  driving_licence: 'Driving licence',
} as const
export type DocumentType = keyof typeof DOCUMENT_TYPES

export type ReviewStatus = 'pending' | 'approved' | 'rejected'

export interface Verification {
  document_type: DocumentType
  status: ReviewStatus
  note: string
  created_at: string
  reviewed_at: string | null
}

export const getMyVerification = async () =>
  (await api.get<Verification | null>('/providers/me/verification')).data

export async function submitVerification(type: string, consent: boolean, file: File) {
  const form = new FormData()
  form.set('document_type', type)
  form.set('consent', String(consent))
  form.set('file', file)
  return (await api.post<Verification>('/providers/me/verification', form)).data
}
