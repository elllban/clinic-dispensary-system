import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Alert, Loading, Modal, PageHeader, Pagination } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { ROLE_REGISTRAR, emptyToNull, formatDate, todayISO } from '../utils'

const LIMIT = 20

const EMPTY_FILTERS = {
  q: '',
  surname: '',
  first_name: '',
  patronymic: '',
  birth_date: '',
  oms_policy: '',
  snils: '',
  phone: '',
}

const EMPTY_PATIENT = {
  surname: '',
  first_name: '',
  patronymic: '',
  birth_date: '',
  sex: '',
  oms_policy: '',
  snils: '',
  address: '',
  phone: '',
  email: '',
}

export default function PatientsPage() {
  const { user } = useAuth()
  const canEdit = user.role.role_name === ROLE_REGISTRAR

  const [patients, setPatients] = useState([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [reloadKey, setReloadKey] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [applied, setApplied] = useState(EMPTY_FILTERS)

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(EMPTY_PATIENT)
  const [modalError, setModalError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const data = await api.get('/api/patients', {
          ...applied,
          limit: LIMIT,
          offset,
        })
        if (!cancelled) {
          setPatients(data.items)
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

  const updateFilter = (name) => (event) => {
    setFilters((current) => ({ ...current, [name]: event.target.value }))
  }

  const applyFilters = (event) => {
    event.preventDefault()
    setOffset(0)
    setApplied({ ...filters })
  }

  const resetFilters = () => {
    setFilters(EMPTY_FILTERS)
    setOffset(0)
    setApplied(EMPTY_FILTERS)
  }

  const openCreate = () => {
    setEditing(null)
    setForm({ ...EMPTY_PATIENT })
    setModalError('')
    setModalOpen(true)
  }

  const openEdit = (patient) => {
    setEditing(patient)
    setForm({
      surname: patient.surname,
      first_name: patient.first_name,
      patronymic: patient.patronymic || '',
      birth_date: patient.birth_date,
      sex: patient.sex,
      oms_policy: patient.oms_policy,
      snils: patient.snils || '',
      address: patient.address || '',
      phone: patient.phone || '',
      email: patient.email || '',
    })
    setModalError('')
    setModalOpen(true)
  }

  const updateField = (name) => (event) => {
    setForm((current) => ({ ...current, [name]: event.target.value }))
  }

  const handleSave = async (event) => {
    event.preventDefault()
    setModalError('')
    setSaving(true)
    const payload = {
      surname: form.surname.trim(),
      first_name: form.first_name.trim(),
      patronymic: emptyToNull(form.patronymic),
      birth_date: form.birth_date,
      sex: form.sex.trim(),
      oms_policy: form.oms_policy.trim(),
      snils: emptyToNull(form.snils),
      address: emptyToNull(form.address),
      phone: emptyToNull(form.phone),
      email: emptyToNull(form.email),
    }
    try {
      if (editing) {
        await api.put(`/api/patients/${editing.id}`, payload)
      } else {
        await api.post('/api/patients', payload)
      }
      setModalOpen(false)
      setReloadKey((key) => key + 1)
    } catch (err) {
      setModalError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Пациенты"
        subtitle="Поиск по базе данных и регистрация пациентов."
        actions={
          canEdit ? (
            <button type="button" className="btn btn-primary" onClick={openCreate}>
              Зарегистрировать пациента
            </button>
          ) : null
        }
      />
      <Alert>{error}</Alert>

      <form className="filter-panel filter-grid" onSubmit={applyFilters}>
        <label className="field">
          <span className="field-label">Общий поиск</span>
          <input
            type="text"
            value={filters.q}
            onChange={updateFilter('q')}
            placeholder="ФИО, ОМС, СНИЛС, телефон, email"
            maxLength={100}
          />
        </label>
        <label className="field">
          <span className="field-label">Фамилия</span>
          <input
            type="text"
            value={filters.surname}
            onChange={updateFilter('surname')}
            maxLength={100}
          />
        </label>
        <label className="field">
          <span className="field-label">Имя</span>
          <input
            type="text"
            value={filters.first_name}
            onChange={updateFilter('first_name')}
            maxLength={100}
          />
        </label>
        <label className="field">
          <span className="field-label">Отчество</span>
          <input
            type="text"
            value={filters.patronymic}
            onChange={updateFilter('patronymic')}
            maxLength={100}
          />
        </label>
        <label className="field">
          <span className="field-label">Дата рождения</span>
          <input type="date" value={filters.birth_date} onChange={updateFilter('birth_date')} />
        </label>
        <label className="field">
          <span className="field-label">Полис ОМС</span>
          <input
            type="text"
            value={filters.oms_policy}
            onChange={updateFilter('oms_policy')}
            maxLength={32}
          />
        </label>
        <label className="field">
          <span className="field-label">СНИЛС</span>
          <input
            type="text"
            value={filters.snils}
            onChange={updateFilter('snils')}
            maxLength={14}
          />
        </label>
        <label className="field">
          <span className="field-label">Телефон</span>
          <input
            type="text"
            value={filters.phone}
            onChange={updateFilter('phone')}
            maxLength={20}
          />
        </label>
        <div className="filter-actions filter-grid-actions">
          <button type="submit" className="btn btn-primary">
            Найти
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
                  <th>Дата рождения</th>
                  <th>Пол</th>
                  <th>Полис ОМС</th>
                  <th>Телефон</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {patients.map((patient) => (
                  <tr key={patient.id}>
                    <td>
                      <Link to={`/patients/${patient.id}`} className="table-link">
                        {patient.full_name}
                      </Link>
                    </td>
                    <td>{formatDate(patient.birth_date)}</td>
                    <td>{patient.sex}</td>
                    <td>{patient.oms_policy}</td>
                    <td>{patient.phone || '—'}</td>
                    <td className="table-actions">
                      <Link to={`/patients/${patient.id}`} className="btn btn-secondary btn-small">
                        Карточка
                      </Link>
                      {canEdit && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-small"
                          onClick={() => openEdit(patient)}
                        >
                          Изменить
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {patients.length === 0 && (
                  <tr>
                    <td colSpan={6} className="table-empty">
                      Пациенты не найдены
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
          title={editing ? 'Изменение данных пациента' : 'Регистрация пациента'}
          onClose={() => setModalOpen(false)}
          wide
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
                <span className="field-label">Дата рождения</span>
                <input
                  type="date"
                  value={form.birth_date}
                  onChange={updateField('birth_date')}
                  max={todayISO()}
                  required
                />
              </label>
              <label className="field">
                <span className="field-label">Пол</span>
                <input
                  type="text"
                  value={form.sex}
                  onChange={updateField('sex')}
                  maxLength={20}
                  placeholder="Например, мужской или женский"
                  required
                />
              </label>
              <label className="field">
                <span className="field-label">Полис ОМС</span>
                <input
                  type="text"
                  value={form.oms_policy}
                  onChange={updateField('oms_policy')}
                  maxLength={32}
                  required
                />
              </label>
              <label className="field">
                <span className="field-label">СНИЛС</span>
                <input
                  type="text"
                  value={form.snils}
                  onChange={updateField('snils')}
                  maxLength={14}
                  placeholder="Необязательно"
                />
              </label>
              <label className="field">
                <span className="field-label">Телефон</span>
                <input
                  type="text"
                  value={form.phone}
                  onChange={updateField('phone')}
                  maxLength={20}
                />
              </label>
              <label className="field field-full">
                <span className="field-label">Email</span>
                <input
                  type="text"
                  value={form.email}
                  onChange={updateField('email')}
                  maxLength={254}
                />
              </label>
              <label className="field field-full">
                <span className="field-label">Адрес</span>
                <textarea
                  value={form.address}
                  onChange={updateField('address')}
                  rows={2}
                />
              </label>
            </div>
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
