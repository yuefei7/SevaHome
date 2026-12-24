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

export interface OfferedService {
  category_id: string
  hourly_rate_paisa: number
}

export const listCategories = async () => (await api.get<Category[]>('/services')).data

export const getMyServices = async () =>
  (await api.get<ProviderService[]>('/providers/me/services')).data
export const saveMyServices = async (services: OfferedService[]) =>
  (await api.put<ProviderService[]>('/providers/me/services', { services })).data
