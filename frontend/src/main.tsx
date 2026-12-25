import '@fontsource-variable/plus-jakarta-sans'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router'
import { AuthProvider } from './auth/AuthContext'
import { GuestOnly, RequireRole } from './auth/routes'
import { Layout } from './components/Layout'
import './index.css'
import { LiveProvider } from './live/LiveContext'
import { ActivityPage } from './pages/admin/ActivityPage'
import { AllBookingsPage } from './pages/admin/AllBookingsPage'
import { CategoriesPage } from './pages/admin/CategoriesPage'
import { CommissionPage } from './pages/admin/CommissionPage'
import { ComplaintsPage } from './pages/admin/ComplaintsPage'
import { OverviewPage } from './pages/admin/OverviewPage'
import { PaymentsPage } from './pages/admin/PaymentsPage'
import { ReviewsPage } from './pages/admin/ReviewsPage'
import { UsersPage } from './pages/admin/UsersPage'
import { VerificationsPage } from './pages/admin/VerificationsPage'
import { BookingPage } from './pages/bookings/BookingPage'
import { BookingsPage } from './pages/bookings/BookingsPage'
import { ChatPage } from './pages/chat/ChatPage'
import { ConversationsPage } from './pages/chat/ConversationsPage'
import { BookPage } from './pages/customer/BookPage'
import { CustomerDashboard } from './pages/customer/CustomerDashboard'
import { EsewaReturnPage } from './pages/customer/EsewaReturnPage'
import { TestPaymentPage } from './pages/customer/TestPaymentPage'
import { NotificationsPage } from './pages/notifications/NotificationsPage'
import { MyAvailabilityPage } from './pages/provider/MyAvailabilityPage'
import { MyServicesPage } from './pages/provider/MyServicesPage'
import { MyVerificationPage } from './pages/provider/MyVerificationPage'
import { ProviderDashboard } from './pages/provider/ProviderDashboard'
import { ForgotPasswordPage } from './pages/public/ForgotPasswordPage'
import { HomePage } from './pages/public/HomePage'
import { LoginPage } from './pages/public/LoginPage'
import { NotFoundPage } from './pages/public/NotFoundPage'
import { RegisterPage } from './pages/public/RegisterPage'
import { ResetPasswordPage } from './pages/public/ResetPasswordPage'
import { WorkerPage } from './pages/public/WorkerPage'
import { WorkersPage } from './pages/public/WorkersPage'

const CUSTOMER_SECTIONS = [
  { to: '/customer', label: 'Profile' },
  { to: '/customer/bookings', label: 'Bookings' },
  { to: '/customer/messages', label: 'Messages' },
]

const PROVIDER_SECTIONS = [
  { to: '/provider', label: 'Profile' },
  { to: '/provider/bookings', label: 'Bookings' },
  { to: '/provider/messages', label: 'Messages' },
  { to: '/provider/availability', label: 'Working hours' },
  { to: '/provider/services', label: 'Services and prices' },
  { to: '/provider/verification', label: 'ID check' },
]

const ADMIN_SECTIONS = [
  { to: '/admin', label: 'Overview' },
  { to: '/admin/users', label: 'Users' },
  { to: '/admin/verifications', label: 'ID checks' },
  { to: '/admin/complaints', label: 'Complaints' },
  { to: '/admin/bookings', label: 'Bookings' },
  { to: '/admin/payments', label: 'Payments' },
  { to: '/admin/commission', label: 'Commission' },
  { to: '/admin/reviews', label: 'Reviews' },
  { to: '/admin/services', label: 'Services' },
  { to: '/admin/activity', label: 'Activity' },
]

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <LiveProvider>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<HomePage />} />
              <Route path="workers" element={<WorkersPage />} />
              <Route path="workers/:id" element={<WorkerPage />} />
              <Route path="reset-password" element={<ResetPasswordPage />} />
              <Route element={<GuestOnly />}>
                <Route path="forgot-password" element={<ForgotPasswordPage />} />
                <Route path="login" element={<LoginPage />} />
                <Route path="register" element={<RegisterPage />} />
              </Route>
              <Route element={<RequireRole role="customer" />}>
                <Route path="workers/:id/book" element={<BookPage />} />
              </Route>
              <Route element={<RequireRole role="customer" sections={CUSTOMER_SECTIONS} />}>
                <Route path="customer" element={<CustomerDashboard />} />
                <Route path="customer/bookings" element={<BookingsPage />} />
                <Route
                  path="customer/bookings/:id/pay/:paymentId"
                  element={<TestPaymentPage />}
                />
                <Route
                  path="customer/bookings/:id/esewa/:paymentId"
                  element={<EsewaReturnPage />}
                />
                <Route path="customer/bookings/:id" element={<BookingPage />} />
                <Route path="customer/messages" element={<ConversationsPage />} />
                <Route path="customer/messages/:id" element={<ChatPage />} />
                <Route path="customer/notifications" element={<NotificationsPage />} />
              </Route>
              <Route element={<RequireRole role="provider" sections={PROVIDER_SECTIONS} />}>
                <Route path="provider" element={<ProviderDashboard />} />
                <Route path="provider/bookings" element={<BookingsPage />} />
                <Route path="provider/bookings/:id" element={<BookingPage />} />
                <Route path="provider/messages" element={<ConversationsPage />} />
                <Route path="provider/messages/:id" element={<ChatPage />} />
                <Route path="provider/notifications" element={<NotificationsPage />} />
                <Route path="provider/availability" element={<MyAvailabilityPage />} />
                <Route path="provider/services" element={<MyServicesPage />} />
                <Route path="provider/verification" element={<MyVerificationPage />} />
              </Route>
              <Route element={<RequireRole role="admin" sections={ADMIN_SECTIONS} />}>
                <Route path="admin" element={<OverviewPage />} />
                <Route path="admin/users" element={<UsersPage />} />
                <Route path="admin/complaints" element={<ComplaintsPage />} />
                <Route path="admin/bookings" element={<AllBookingsPage />} />
                <Route path="admin/activity" element={<ActivityPage />} />
                <Route path="admin/verifications" element={<VerificationsPage />} />
                <Route path="admin/services" element={<CategoriesPage />} />
                <Route path="admin/payments" element={<PaymentsPage />} />
                <Route path="admin/commission" element={<CommissionPage />} />
                <Route path="admin/reviews" element={<ReviewsPage />} />
              </Route>
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
        </LiveProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
