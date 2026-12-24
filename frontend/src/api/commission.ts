import { api } from './client'

export interface MyCommission {
  /** How many first jobs have no commission. */
  free_jobs: number
  free_jobs_left: number
  rate_percent: number
  owed_paisa: number
}

export const getMyCommission = async () =>
  (await api.get<MyCommission>('/providers/me/commission')).data

export interface WorkerCommission {
  provider_id: string
  provider_name: string
  finished_jobs: number
  total_paisa: number
  owed_paisa: number
}

export const listCommission = async (params: { limit: number; offset: number }) =>
  (await api.get<{ items: WorkerCommission[]; total: number }>('/admin/commission', { params }))
    .data
/** The amount is what the admin saw. The API refuses if more is owed by now. */
export const markCommissionPaid = (providerId: string, amount_paisa: number) =>
  api.post(`/admin/commission/${providerId}/paid`, { amount_paisa })
