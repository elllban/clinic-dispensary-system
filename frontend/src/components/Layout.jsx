import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ROLE_ADMIN, ROLE_MEDWORKER, ROLE_REGISTRAR, roleLabel } from '../utils'
import { Modal } from './ui'

const NAVIGATION = {
  [ROLE_ADMIN]: [
    { to: '/admin/users', label: 'Пользователи' },
    { to: '/admin/doctors', label: 'Врачи' },
    { to: '/admin/specialties', label: 'Специальности' },
    { to: '/admin/cabinets', label: 'Кабинеты' },
    { to: '/admin/exam-types', label: 'Виды осмотров' },
    { to: '/admin/services', label: 'Медицинские услуги' },
  ],
  [ROLE_REGISTRAR]: [
    { to: '/patients', label: 'Пациенты' },
    { to: '/schedule', label: 'Расписание' },
    { to: '/reports', label: 'Отчёты' },
  ],
  [ROLE_MEDWORKER]: [
    { to: '/exams', label: 'Мои осмотры' },
    { to: '/patients', label: 'Пациенты' },
    { to: '/reports', label: 'Отчёты' },
  ],
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const roleName = user.role.role_name
  const links = [{ to: '/', label: 'Главная', end: true }, ...(NAVIGATION[roleName] || [])]
  const [logoutConfirmOpen, setLogoutConfirmOpen] = useState(false)
  const [loggingOut, setLoggingOut] = useState(false)

  const closeLogoutModal = () => {
    if (!loggingOut) setLogoutConfirmOpen(false)
  }

  const handleLogout = async () => {
    setLoggingOut(true)
    try {
      await logout()
      navigate('/login', { replace: true })
    } finally {
      setLoggingOut(false)
      setLogoutConfirmOpen(false)
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            +
          </span>
          <div>
            <div className="brand-title">Клиника</div>
            <div className="brand-subtitle">Диспансеризация и профосмотры</div>
          </div>
        </div>

        <nav className="nav" aria-label="Основная навигация">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className={({ isActive }) => `nav-link ${isActive ? 'nav-link-active' : ''}`}
            >
              {link.label}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-user">
            <div className="sidebar-user-name">{user.full_name}</div>
            <div className="sidebar-user-role">{roleLabel(roleName)}</div>
          </div>
          <button
            type="button"
            className="btn btn-sidebar"
            onClick={() => setLogoutConfirmOpen(true)}
          >
            Выйти
          </button>
        </div>
      </aside>

      <div className="main-area">
        <main className="content">
          <Outlet />
        </main>
      </div>

      {logoutConfirmOpen && (
        <Modal title="Выход из системы" onClose={closeLogoutModal}>
          <p className="confirm-text">Вы уверены, что хотите выйти?</p>
          <div className="form-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={closeLogoutModal}
              disabled={loggingOut}
            >
              Отмена
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={handleLogout}
              disabled={loggingOut}
            >
              {loggingOut ? 'Выход…' : 'Выйти'}
            </button>
          </div>
        </Modal>
      )}
    </div>
  )
}
