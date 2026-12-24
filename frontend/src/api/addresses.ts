import type { District } from './auth'
import { api } from './client'

export interface NewAddress {
  district: District
  municipality: string
  ward_no: number
  tole: string
  landmark: string
}

export interface Address extends NewAddress {
  id: string
}

export const listAddresses = async () => (await api.get<Address[]>('/customers/me/addresses')).data
export const addAddress = async (address: NewAddress) =>
  (await api.post<Address>('/customers/me/addresses', address)).data
export const removeAddress = (id: string) => api.delete(`/customers/me/addresses/${id}`)
