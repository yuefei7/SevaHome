import axios from 'axios'
import { createContext, type ReactNode, useCallback, useContext, useEffect, useState } from 'react'
import * as authApi from '../api/auth'
import type { TokenResponse, User } from '../api/auth'
import { refreshSession, setAccessToken, setSessionEndedHandler } from '../api/client'

/** 'offline' means we could not ask the server, which is not the same as logged out. */
type Status = 'loading' | 'ready' | 'offline'

interface AuthValue {
  status: Status
  user: User | null
  signIn: (response: TokenResponse) => void
  logOut: () => Promise<void>
  setFullName: (name: string) => void
  retry: () => void
}

const AuthContext = createContext<AuthValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>('loading')
  const [user, setUser] = useState<User | null>(null)

  // After a page reload the access token is gone, so ask for a new one with the cookie.
  const restore = useCallback(async () => {
    setStatus('loading')
    try {
      setUser((await refreshSession()).user)
      setStatus('ready')
    } catch (error) {
      const loggedOut = axios.isAxiosError(error) && error.response?.status === 401
      setStatus(loggedOut ? 'ready' : 'offline')
    }
  }, [])

  useEffect(() => {
    setSessionEndedHandler(() => setUser(null))
    void restore()
  }, [restore])

  const value: AuthValue = {
    status,
    user,
    signIn: (response) => {
      setAccessToken(response.access_token)
      setUser(response.user)
    },
    logOut: async () => {
      await authApi.logout()
      setAccessToken(null)
      setUser(null)
    },
    setFullName: (full_name) => setUser((current) => current && { ...current, full_name }),
    retry: () => void restore(),
  }
  return <AuthContext value={value}>{children}</AuthContext>
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider')
  return value
}
