import '@fontsource-variable/plus-jakarta-sans'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router'
import { AuthProvider } from './auth/AuthContext'
import { GuestOnly, RequireRole } from './auth/routes'
import { Layout } from './components/Layout'
import './index.css'
import { AdminDashboard } from './pages/admin/AdminDashboard'
import { CustomerDashboard } from './pages/customer/CustomerDashboard'
import { ProviderDashboard } from './pages/provider/ProviderDashboard'
import { HomePage } from './pages/public/HomePage'
import { LoginPage } from './pages/public/LoginPage'
import { NotFoundPage } from './pages/public/NotFoundPage'
import { RegisterPage } from './pages/public/RegisterPage'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<HomePage />} />
            <Route element={<GuestOnly />}>
              <Route path="login" element={<LoginPage />} />
              <Route path="register" element={<RegisterPage />} />
            </Route>
            <Route element={<RequireRole role="customer" />}>
              <Route path="customer" element={<CustomerDashboard />} />
            </Route>
            <Route element={<RequireRole role="provider" />}>
              <Route path="provider" element={<ProviderDashboard />} />
            </Route>
            <Route element={<RequireRole role="admin" />}>
              <Route path="admin" element={<AdminDashboard />} />
            </Route>
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
