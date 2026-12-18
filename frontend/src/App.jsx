import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import { useAuth } from './context/AuthContext'
import {
  ROLE_ADMIN,
  ROLE_MEDWORKER,
  ROLE_REGISTRAR,
} from './utils'
import DashboardPage from './pages/DashboardPage'
import LoginPage from './pages/LoginPage'
import NotFoundPage from './pages/NotFoundPage'
import UsersPage from './pages/UsersPage'
import DoctorsPage from './pages/DoctorsPage'
import {
  CabinetsPage,
  ExamTypesPage,
  MedicalServicesPage,
  SpecialtiesPage,
} from './pages/Directories'
import PatientsPage from './pages/PatientsPage'
import PatientCardPage from './pages/PatientCardPage'
import SchedulePage from './pages/SchedulePage'
import ExamsListPage from './pages/ExamsListPage'
import ExamDetailPage from './pages/ExamDetailPage'
import ReportsPage from './pages/ReportsPage'

function RequireAuth() {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) {
    return (
      <div className="fullscreen-loader">
        <div className="spinner" aria-hidden="true" />
        <span>Загрузка…</span>
      </div>
    )
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location }} />
  }
  return <Outlet />
}

function RequireRole({ roles, children }) {
  const { user } = useAuth()
  if (!user || !roles.includes(user.role.role_name)) {
    return <Navigate to="/" replace />
  }
  return children
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />

          <Route
            path="admin/users"
            element={
              <RequireRole roles={[ROLE_ADMIN]}>
                <UsersPage />
              </RequireRole>
            }
          />
          <Route
            path="admin/doctors"
            element={
              <RequireRole roles={[ROLE_ADMIN]}>
                <DoctorsPage />
              </RequireRole>
            }
          />
          <Route
            path="admin/specialties"
            element={
              <RequireRole roles={[ROLE_ADMIN]}>
                <SpecialtiesPage />
              </RequireRole>
            }
          />
          <Route
            path="admin/cabinets"
            element={
              <RequireRole roles={[ROLE_ADMIN]}>
                <CabinetsPage />
              </RequireRole>
            }
          />
          <Route
            path="admin/exam-types"
            element={
              <RequireRole roles={[ROLE_ADMIN]}>
                <ExamTypesPage />
              </RequireRole>
            }
          />
          <Route
            path="admin/services"
            element={
              <RequireRole roles={[ROLE_ADMIN]}>
                <MedicalServicesPage />
              </RequireRole>
            }
          />

          <Route
            path="patients"
            element={
              <RequireRole roles={[ROLE_REGISTRAR, ROLE_MEDWORKER]}>
                <PatientsPage />
              </RequireRole>
            }
          />
          <Route
            path="patients/:patientId"
            element={
              <RequireRole roles={[ROLE_REGISTRAR, ROLE_MEDWORKER]}>
                <PatientCardPage />
              </RequireRole>
            }
          />
          <Route
            path="schedule"
            element={
              <RequireRole roles={[ROLE_REGISTRAR]}>
                <SchedulePage />
              </RequireRole>
            }
          />
          <Route
            path="exams"
            element={
              <RequireRole roles={[ROLE_MEDWORKER]}>
                <ExamsListPage />
              </RequireRole>
            }
          />
          <Route
            path="exams/:examId"
            element={
              <RequireRole roles={[ROLE_REGISTRAR, ROLE_MEDWORKER]}>
                <ExamDetailPage />
              </RequireRole>
            }
          />
          <Route
            path="reports"
            element={
              <RequireRole roles={[ROLE_REGISTRAR, ROLE_MEDWORKER]}>
                <ReportsPage />
              </RequireRole>
            }
          />
        </Route>
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}
