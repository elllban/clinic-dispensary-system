import { useEffect, useState } from 'react'
import { api } from '../api'
import { Alert, Loading, Modal, PageHeader, Pagination, StatusBadge } from '../components/ui'
import { ROLE_REGISTRAR, emptyToNull, roleLabel } from '../utils'

const LIMIT = 20

const EMPTY_FORM = {
  role_id: '',
  surname: '',
  first_name: '',
  patronymic: '',
  login: '',
  password: '',
  is_blocked: false,
}

export default function UsersPage() {
  const [roles, setRoles] = useState([])
  const [users, setUsers] = useState([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [reloadKey, setReloadKey] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [q, setQ] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [blockedFilter, setBlockedFilter] = useState('all')
  const [applied, setApplied] = useState({ q: '', role_id: '', is_blocked: 'all' })

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [modalError, setModalError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    api
      .get('/api/directories/roles')
      .then((data) => {
        if (!cancelled) setRoles(data)
      })
      .catch((err) => {
        if (!cancelled) setError(err.message)
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const data = await api.get('/api/admin/users', {
          q: applied.q,
          role_id: applied.role_id,
          is_blocked: applied.is_blocked === 'all' ? '' : applied.is_blocked,
          limit: LIMIT,
          offset,
        })
        if (!cancelled) {
          setUsers(data.items)
          setTotal(data.total)
        }
      } catch (err) {
        if (!cancelled) setError(err.message)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => {
      cancelled = true
    }
  }, [applied, offset, reloadKey])

  const applyFilters = (event) => {
    event.preventDefault()
    setOffset(0)
    setApplied({ q: q.trim(), role_id: roleFilter, is_blocked: blockedFilter })
  }

  const resetFilters = () => {
    setQ('')
    setRoleFilter('')
    setBlockedFilter('all')
    setOffset(0)
    setApplied({ q: '', role_id: '', is_blocked: 'all' })
  }

  const openCreate = () => {
    const defaultRole =
      roles.find((role) => role.role_name === ROLE_REGISTRAR)?.id ?? roles[0]?.id ?? ''
    setEditing(null)
    setForm({ ...EMPTY_FORM, role_id: defaultRole ? String(defaultRole) : '' })
    setModalError('')
    setModalOpen(true)
  }

  const openEdit = (user) => {
    setEditing(user)
    setForm({
      role_id: String(user.role_id),
      surname: user.surname,
      first_name: user.first_name,
      patronymic: user.patronymic || '',
      login: user.login,
      password: '',
      is_blocked: user.is_blocked,
    })
    setModalError('')
    setModalOpen(true)
  }

  const updateField = (field) => (event) => {
    const value = field === 'is_blocked' ? event.target.checked : event.target.value
    setForm((current) => ({ ...current, [field]: value }))
  }

  const handleSave = async (event) => {
    event.preventDefault()
    setModalError('')
    setSaving(true)
    const payload = {
      role_id: Number(form.role_id),
      surname: form.surname.trim(),
      first_name: form.first_name.trim(),
      patronymic: emptyToNull(form.patronymic),
      login: form.login.trim(),
      password: form.password ? form.password : null,
      is_blocked: form.is_blocked,
    }
    try {
      if (editing) {
        await api.put(`/api/admin/users/${editing.id}`, payload)
      } else {
        await api.post('/api/admin/users', payload)
      }
      setModalOpen(false)
      setReloadKey((key) => key + 1)
    } catch (err) {
      setModalError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const toggleBlocked = async (user) => {
    if (!user.is_blocked && !window.confirm(`Заблокировать пользователя «${user.full_name}»?`)) {
      return
    }
    setError('')
    try {
      await api.put(`/api/admin/users/${user.id}`, {
        role_id: user.role_id,
        surname: user.surname,
        first_name: user.first_name,
        patronymic: user.patronymic,
        login: user.login,
        password: null,
        is_blocked: !user.is_blocked,
      })
      setReloadKey((key) => key + 1)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <PageHeader
        title="Пользователи"
        subtitle="Учётные записи администраторов, регистраторов и медработников."
        actions={
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            Создать пользователя
          </button>
        }
      />

      <Alert>{error}</Alert>

      <form className="filter-panel" onSubmit={applyFilters}>
        <label className="field">
          <span className="field-label">Поиск по ФИО или логину</span>
          <input
            type="text"
            value={q}
            onChange={(event) => setQ(event.target.value)}
            maxLength={100}
            placeholder="Например, Иванова или reg"
          />
        </label>
        <label className="field">
          <span className="field-label">Роль</span>
          <select value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)}>
            <option value="">Все роли</option>
            {roles.map((role) => (
              <option key={role.id} value={role.id}>
                {roleLabel(role.role_name)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">Статус</span>
          <select value={blockedFilter} onChange={(event) => setBlockedFilter(event.target.value)}>
            <option value="all">Все</option>
            <option value="false">Активные</option>
            <option value="true">Заблокированные</option>
          </select>
        </label>
        <div className="filter-actions">
          <button type="submit" className="btn btn-primary">
            Применить
          </button>
          <button type="button" className="btn btn-secondary" onClick={resetFilters}>
            Сбросить
          </button>
        </div>
      </form>

      <div className="card table-card">
        {loading ? (
          <Loading />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ФИО</th>
                  <th>Логин</th>
                  <th>Роль</th>
                  <th>Статус</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={user.id}>
                    <td>{user.full_name}</td>
                    <td>{user.login}</td>
                    <td>{roleLabel(user.role.role_name)}</td>
                    <td>
                      <StatusBadge tone={user.is_blocked ? 'danger' : 'success'}>
                        {user.is_blocked ? 'Заблокирован' : 'Активен'}
                      </StatusBadge>
                    </td>
                    <td className="table-actions">
                      <button
                        type="button"
                        className="btn btn-secondary btn-small"
                        onClick={() => openEdit(user)}
                      >
                        Изменить
                      </button>
                      <button
                        type="button"
                        className={`btn btn-small ${
                          user.is_blocked ? 'btn-secondary' : 'btn-danger-outline'
                        }`}
                        onClick={() => toggleBlocked(user)}
                      >
                        {user.is_blocked ? 'Разблокировать' : 'Заблокировать'}
                      </button>
                    </td>
                  </tr>
                ))}
                {users.length === 0 && (
                  <tr>
                    <td colSpan={5} className="table-empty">
                      Пользователи не найдены
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
        <Pagination offset={offset} limit={LIMIT} total={total} onChange={setOffset} />
      </div>

      {modalOpen && (
        <Modal
          title={editing ? 'Изменение пользователя' : 'Новый пользователь'}
          onClose={() => setModalOpen(false)}
        >
          <form className="form-stack" onSubmit={handleSave}>
            <Alert>{modalError}</Alert>
            <div className="form-grid">
              <label className="field">
                <span className="field-label">Фамилия</span>
                <input
                  type="text"
                  value={form.surname}
                  onChange={updateField('surname')}
                  maxLength={100}
                  required
                />
              </label>
              <label className="field">
                <span className="field-label">Имя</span>
                <input
                  type="text"
                  value={form.first_name}
                  onChange={updateField('first_name')}
                  maxLength={100}
                  required
                />
              </label>
              <label className="field">
                <span className="field-label">Отчество</span>
                <input
                  type="text"
                  value={form.patronymic}
                  onChange={updateField('patronymic')}
                  maxLength={100}
                />
              </label>
              <label className="field">
                <span className="field-label">Роль</span>
                <select value={form.role_id} onChange={updateField('role_id')} required>
                  <option value="">Выберите роль</option>
                  {roles.map((role) => (
                    <option key={role.id} value={role.id}>
                      {roleLabel(role.role_name)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span className="field-label">Логин</span>
                <input
                  type="text"
                  value={form.login}
                  onChange={updateField('login')}
                  maxLength={64}
                  autoComplete="off"
                  required
                />
              </label>
              <label className="field">
                <span className="field-label">
                  {editing ? 'Новый пароль (необязательно)' : 'Пароль'}
                </span>
                <input
                  type="password"
                  value={form.password}
                  onChange={updateField('password')}
                  minLength={8}
                  maxLength={128}
                  autoComplete="new-password"
                  required={!editing}
                  placeholder={editing ? 'Оставьте пустым, чтобы не менять' : 'Не менее 8 символов'}
                />
              </label>
            </div>
            <label className="checkbox-field">
              <input
                type="checkbox"
                checked={form.is_blocked}
                onChange={updateField('is_blocked')}
              />
              <span>Учётная запись заблокирована</span>
            </label>
            <div className="form-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setModalOpen(false)}
              >
                Отмена
              </button>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? 'Сохранение…' : 'Сохранить'}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}
