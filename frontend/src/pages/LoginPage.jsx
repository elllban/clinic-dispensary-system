import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Alert } from '../components/ui'
import { useAuth } from '../context/AuthContext'

export default function LoginPage() {
  const { user, loading, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [loginValue, setLoginValue] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (!loading && user) {
    return <Navigate to="/" replace />
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(loginValue.trim(), password)
      const from = location.state?.from
      const target = from ? `${from.pathname}${from.search || ''}` : '/'
      navigate(target, { replace: true })
    } catch (err) {
      setError(err.message || 'Не удалось войти')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-brand">
          <span className="brand-mark brand-mark-large" aria-hidden="true">
            +
          </span>
          <div>
            <div className="login-title">Информационная система учёта диспансеризации</div>
            <div className="login-subtitle">и профилактических осмотров в поликлинике</div>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="form-stack" noValidate>
          <h1>Вход в систему</h1>
          <Alert>{error}</Alert>
          <label className="field">
            <span className="field-label">Логин</span>
            <input
              type="text"
              value={loginValue}
              onChange={(event) => setLoginValue(event.target.value)}
              autoComplete="username"
              maxLength={64}
              required
              autoFocus
            />
          </label>
          <label className="field">
            <span className="field-label">Пароль</span>
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              maxLength={128}
              required
            />
          </label>
          <button
            type="submit"
            className="btn btn-primary btn-block"
            disabled={submitting || !loginValue.trim() || !password}
          >
            {submitting ? 'Выполняется вход…' : 'Войти'}
          </button>
        </form>
      </div>
    </div>
  )
}
