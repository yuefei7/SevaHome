import { api } from './client'

export interface WorkingDay {
  /** 0 is Monday, 6 is Sunday. */
  weekday: number
  /** Whole hours by the clock in Nepal, such as 09:00:00. */
  start_time: string
  end_time: string
}

export interface Slot {
  start: string
  /** Longest booking that can start at this time. */
  max_hours: number
}

/** The furthest ahead that the API takes bookings. */
export const MAX_DAYS_AHEAD = 60

export const getMyAvailability = async () =>
  (await api.get<WorkingDay[]>('/providers/me/availability')).data
export const saveMyAvailability = async (days: WorkingDay[]) =>
  (await api.put<WorkingDay[]>('/providers/me/availability', { days })).data

/** Free start times on one date, given as YYYY-MM-DD in Nepal. */
export const getSlots = async (workerId: string, date: string) =>
  (await api.get<Slot[]>(`/providers/${workerId}/slots`, { params: { date } })).data
