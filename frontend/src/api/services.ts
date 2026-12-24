import { api } from './client'

export interface Category {
  id: string
  name: string
  slug: string
  description: string
  is_care_service: boolean
}

export interface ProviderService {
  category: Category
  /** Money is whole paisa everywhere in the API. 100 paisa is 1 rupee. */
  hourly_rate_paisa: number
}

/** A worker's own job. It has no price until they set one, and customers cannot see it yet. */
export interface MyService {
  category: Category
  hourly_rate_paisa: number | null
}

export interface OfferedService {
  category_id: string
  hourly_rate_paisa: number
}

export const listCategories = async () => (await api.get<Category[]>('/services')).data

export const getMyServices = async () =>
  (await api.get<MyService[]>('/providers/me/services')).data
export const saveMyServices = async (services: OfferedService[]) =>
  (await api.put<MyService[]>('/providers/me/services', { services })).data
