import type { District } from './auth'
import type { WorkingDay } from './availability'
import { api } from './client'
import type { ProviderService } from './services'

/** What anyone can see about a worker. */
export interface Worker {
  id: string
  full_name: string
  bio: string
  years_experience: number
  district: District
  photo_url: string | null
  /** From 1 to 5, or null without reviews. */
  rating_avg: number | null
  rating_count: number
  services: ProviderService[]
  /** Usual working hours. Weekdays that are missing are days off. */
  availability: WorkingDay[]
}

export interface WorkerFilters {
  q?: string
  category?: string
  district?: string
  max_rate_paisa?: number
  date?: string
  min_rating?: number
  sort?: 'price' | 'rating'
  limit: number
  offset: number
}

export const searchWorkers = async (params: WorkerFilters) =>
  (await api.get<{ items: Worker[]; total: number }>('/providers', { params })).data
export const getWorker = async (id: string) =>
  (await api.get<Worker>(`/providers/${encodeURIComponent(id)}`)).data
