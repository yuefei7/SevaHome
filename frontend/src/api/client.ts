import axios, { type InternalAxiosRequestConfig } from 'axios'
import type { TokenResponse } from './auth'

export const api = axios.create({ baseURL: '/api/v1', withCredentials: true })

// Kept in memory only, so a script cannot read it from browser storage.
let accessToken: string | null = null
let onSessionEnded = () => {}

export function setAccessToken(token: string | null) {
  accessToken = token
}

export function setSessionEndedHandler(handler: () => void) {
  onSessionEnded = handler
}

let pendingRefresh: Promise<TokenResponse> | null = null

/** Get a new access token from the login cookie. Simultaneous callers share one request. */
export function refreshSession(): Promise<TokenResponse> {
  pendingRefresh ??= api
    .post<TokenResponse>('/auth/refresh')
    .then(({ data }) => {
      setAccessToken(data.access_token)
      return data
    })
    .finally(() => {
      pendingRefresh = null
    })
  return pendingRefresh
}

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  return config
})

type RetriableConfig = InternalAxiosRequestConfig & { retried?: boolean }

// When the 15-minute access token runs out, refresh it once and repeat the request.
api.interceptors.response.use(undefined, async (error: unknown) => {
  if (!axios.isAxiosError(error) || error.response?.status !== 401) throw error
  const config = error.config as RetriableConfig | undefined
  if (!config || config.retried || config.url?.startsWith('/auth/')) throw error

  try {
    await refreshSession()
  } catch (refreshError) {
    if (axios.isAxiosError(refreshError) && refreshError.response?.status === 401) {
      setAccessToken(null)
      onSessionEnded()
    }
    throw refreshError
  }
  config.retried = true
  return api(config)
})
