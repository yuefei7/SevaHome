import '@fontsource-variable/plus-jakarta-sans'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router'
import { AuthProvider } from './auth/AuthContext'
import { GuestOnly, RequireRole } from './auth/routes'
import { Layout } from './components/Layout'
import './index.css'
import { AdminDashboard } from './pages/admin/AdminDashboard'
import { CategoriesPage } from './pages/admin/CategoriesPage'
import { VerificationsPage } from './pages/admin/VerificationsPage'
import { CustomerDashboard } from './pages/customer/CustomerDashboard'
import { MyServicesPage } from './pages/provider/MyServicesPage'
import { MyVerificationPage } from './pages/provider/MyVerificationPage'
import { ProviderDashboard } from './pages/provider/ProviderDashboard'
import { HomePage } from './pages/public/HomePage'
import { LoginPage } from './pages/public/LoginPage'
import { NotFoundPage } from './pages/public/NotFoundPage'
import { RegisterPage } from './pages/public/RegisterPage'
import { WorkerPage } from './pages/public/WorkerPage'
import { WorkersPage } from './pages/public/WorkersPage'

const PROVIDER_SECTIONS = [
  { to: '/provider', label: 'Profile' },
  { to: '/provider/services', label: 'Services and prices' },
  { to: '/provider/verification', label: 'ID check' },
]

const ADMIN_SECTIONS = [
  { to: '/admin', label: 'Users' },
  { to: '/admin/verifications', label: 'ID checks' },
  { to: '/admin/services', label: 'Services' },
]

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<HomePage />} />
            <Route path="workers" element={<WorkersPage />} />
            <Route path="workers/:id" element={<WorkerPage />} />
            <Route element={<GuestOnly />}>
              <Route path="login" element={<LoginPage />} />
              <Route path="register" element={<RegisterPage />} />
            </Route>
            <Route element={<RequireRole role="customer" />}>
              <Route path="customer" element={<CustomerDashboard />} />
            </Route>
            <Route element={<RequireRole role="provider" sections={PROVIDER_SECTIONS} />}>
              <Route path="provider" element={<ProviderDashboard />} />
              <Route path="provider/services" element={<MyServicesPage />} />
              <Route path="provider/verification" element={<MyVerificationPage />} />
            </Route>
            <Route element={<RequireRole role="admin" sections={ADMIN_SECTIONS} />}>
              <Route path="admin" element={<AdminDashboard />} />
              <Route path="admin/verifications" element={<VerificationsPage />} />
              <Route path="admin/services" element={<CategoriesPage />} />
            </Route>
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
