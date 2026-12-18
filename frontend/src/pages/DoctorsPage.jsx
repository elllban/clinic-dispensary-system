import { useEffect, useState } from 'react'
import { api } from '../api'
import { Alert, Loading, Modal, PageHeader } from '../components/ui'
import { ROLE_MEDWORKER, fullName } from '../utils'

const EMPTY_FORM = { user_id: '', specialty_id: '', cabinet_id: '' }

export default function DoctorsPage() {
  const [doctors, setDoctors] = useState([])
  const [users, setUsers] = useState([])
  const [specialties, setSpecialties] = useState([])
  const [cabinets, setCabinets] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [modalError, setModalError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const [doctorsData, usersData, specialtiesData, cabinetsData] = await Promise.all([
          api.get('/api/admin/doctors'),
          api.get('/api/admin/users', { limit: 200, offset: 0 }),
          api.get('/api/directories/specialties'),
          api.get('/api/directories/cabinets'),
        ])
        if (cancelled) return
        setDoctors(doctorsData)
        setUsers(usersData.items)
        setSpecialties(specialtiesData)
        setCabinets(cabinetsData)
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
  }, [reloadKey])

  const assignedUserIds = new Set(doctors.map((doctor) => doctor.user_id))
  const candidateUsers = users.filter(
    (user) =>
      user.role.role_name === ROLE_MEDWORKER &&
      (!assignedUserIds.has(user.id) || (editing && editing.user_id === user.id)),
  )

  const openCreate = () => {
    setEditing(null)
    setForm({ ...EMPTY_FORM })
    setModalError('')
    setModalOpen(true)
  }

  const openEdit = (doctor) => {
    setEditing(doctor)
    setForm({
      user_id: String(doctor.user_id),
      specialty_id: String(doctor.specialty_id),
      cabinet_id: String(doctor.cabinet_id),
    })
    setModalError('')
    setModalOpen(true)
  }

  const updateField = (field) => (event) => {
    setForm((current) => ({ ...current, [field]: event.target.value }))
  }

  const handleSave = async (event) => {
    event.preventDefault()
    setModalError('')
    setSaving(true)
    const payload = {
      user_id: Number(form.user_id),
      specialty_id: Number(form.specialty_id),
      cabinet_id: Number(form.cabinet_id),
    }
    try {
      if (editing) {
        await api.put(`/api/admin/doctors/${editing.id}`, payload)
      } else {
        await api.post('/api/admin/doctors', payload)
      }
      setModalOpen(false)
      setReloadKey((key) => key + 1)
    } catch (err) {
      setModalError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (doctor) => {
    if (
      !window.confirm(
        `Удалить профиль врача «${doctor.full_name}»? Если по нему есть осмотры или назначения, удаление будет запрещено.`,
      )
    ) {
      return
    }
    setError('')
    try {
      await api.delete(`/api/admin/doctors/${doctor.id}`)
      setReloadKey((key) => key + 1)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <PageHeader
        title="Врачи"
        subtitle="Профили медработников: специальность и кабинет."
        actions={
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            Добавить врача
          </button>
        }
      />
      <Alert>{error}</Alert>

      <div className="card table-card">
        {loading ? (
          <Loading />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ФИО врача</th>
                  <th>Логин</th>
                  <th>Специальность</th>
                  <th>Кабинет</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {doctors.map((doctor) => (
                  <tr key={doctor.id}>
                    <td>{doctor.full_name}</td>
                    <td>{doctor.user.login}</td>
                    <td>{doctor.specialty.name}</td>
                    <td>
                      {doctor.cabinet.cabinet_number}
                      {doctor.cabinet.location ? ` · ${doctor.cabinet.location}` : ''}
                    </td>
                    <td className="table-actions">
                      <button
                        type="button"
                        className="btn btn-secondary btn-small"
                        onClick={() => openEdit(doctor)}
                      >
                        Изменить
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger-outline btn-small"
                        onClick={() => handleDelete(doctor)}
                      >
                        Удалить
                      </button>
                    </td>
                  </tr>
                ))}
                {doctors.length === 0 && (
                  <tr>
                    <td colSpan={5} className="table-empty">
                      Профили врачей ещё не созданы
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {modalOpen && (
        <Modal
          title={editing ? 'Изменение профиля врача' : 'Новый профиль врача'}
          onClose={() => setModalOpen(false)}
        >
          <form className="form-stack" onSubmit={handleSave}>
            <Alert>{modalError}</Alert>
            <label className="field">
              <span className="field-label">Пользователь с ролью «Медработник»</span>
              <select
                value={form.user_id}
                onChange={updateField('user_id')}
                required
              >
                <option value="">Выберите пользователя</option>
                {candidateUsers.map((user) => (
                  <option key={user.id} value={user.id}>
                    {fullName(user)} ({user.login})
                  </option>
                ))}
              </select>
              {candidateUsers.length === 0 && (
                <span className="field-hint">
                  Нет доступных пользователей с ролью «Медработник». Сначала создайте такого
                  пользователя в разделе «Пользователи».
                </span>
              )}
            </label>
            <label className="field">
              <span className="field-label">Специальность</span>
              <select
                value={form.specialty_id}
                onChange={updateField('specialty_id')}
                required
              >
                <option value="">Выберите специальность</option>
                {specialties.map((specialty) => (
                  <option key={specialty.id} value={specialty.id}>
                    {specialty.name}
                  </option>
                ))}
              </select>
              {specialties.length === 0 && (
                <span className="field-hint">Справочник специальностей пуст.</span>
              )}
            </label>
            <label className="field">
              <span className="field-label">Кабинет</span>
              <select value={form.cabinet_id} onChange={updateField('cabinet_id')} required>
                <option value="">Выберите кабинет</option>
                {cabinets.map((cabinet) => (
                  <option key={cabinet.id} value={cabinet.id}>
                    {cabinet.cabinet_number}
                    {cabinet.location ? ` — ${cabinet.location}` : ''}
                  </option>
                ))}
              </select>
              {cabinets.length === 0 && (
                <span className="field-hint">Справочник кабинетов пуст.</span>
              )}
            </label>
            <div className="form-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setModalOpen(false)}
              >
                Отмена
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={saving || candidateUsers.length === 0}
              >
                {saving ? 'Сохранение…' : 'Сохранить'}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}
