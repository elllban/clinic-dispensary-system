import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import {
  Alert,
  Loading,
  Modal,
  PageHeader,
  Pagination,
  StatusBadge,
} from '../components/ui'
import {
  examStatusTone,
  formatDate,
  monthRange,
  todayISO,
} from '../utils'

const LIMIT = 20

function defaultFilters() {
  const today = todayISO()
  return {
    date_from: today,
    date_to: today,
    doctor_id: '',
    exam_type_id: '',
    exam_status_id: '',
  }
}

export default function SchedulePage() {
  const [searchParams] = useSearchParams()
  const prefillPatientId = searchParams.get('patient_id')

  const [exams, setExams] = useState([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [reloadKey, setReloadKey] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [directories, setDirectories] = useState({
    doctors: [],
    examTypes: [],
    examStatuses: [],
  })
  const [filters, setFilters] = useState(defaultFilters)
  const [applied, setApplied] = useState(defaultFilters)

  const [modalOpen, setModalOpen] = useState(false)
  const [selectedPatient, setSelectedPatient] = useState(null)
  const [patientQuery, setPatientQuery] = useState('')
  const [patientResults, setPatientResults] = useState([])
  const [patientSearched, setPatientSearched] = useState(false)
  const [patientSearching, setPatientSearching] = useState(false)
  const [form, setForm] = useState({
    doctor_id: '',
    exam_type_id: '',
    planned_date: todayISO(),
  })
  const [modalError, setModalError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function loadDirectories() {
      try {
        const [doctorsData, examTypesData, statusesData] = await Promise.all([
          api.get('/api/doctors'),
          api.get('/api/directories/exam-types'),
          api.get('/api/directories/exam-statuses'),
        ])
        if (!cancelled) {
          setDirectories({
            doctors: doctorsData,
            examTypes: examTypesData,
            examStatuses: statusesData,
          })
        }
      } catch (err) {
        if (!cancelled) setError(err.message)
      }
    }
    loadDirectories()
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
        const data = await api.get('/api/exams', {
          ...applied,
          limit: LIMIT,
          offset,
        })
        if (!cancelled) {
          setExams(data.items)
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

  const setPeriod = (dateFrom, dateTo) => {
    const next = { ...filters, date_from: dateFrom, date_to: dateTo }
    setFilters(next)
    setOffset(0)
    setApplied(next)
  }

  const resetFilters = () => {
    const next = defaultFilters()
    setFilters(next)
    setOffset(0)
    setApplied(next)
  }

  const openCreate = async (patientId = '') => {
    setModalOpen(true)
    setModalError('')
    setSelectedPatient(null)
    setPatientQuery('')
    setPatientResults([])
    setPatientSearched(false)
    setForm({ doctor_id: '', exam_type_id: '', planned_date: todayISO() })
    if (patientId) {
      try {
        const patient = await api.get(`/api/patients/${patientId}`)
        setSelectedPatient(patient)
      } catch (err) {
        setModalError(err.message)
      }
    }
  }

  const updateForm = (name) => (event) => {
    setForm((current) => ({ ...current, [name]: event.target.value }))
  }

  const searchPatients = async () => {
    setModalError('')
    setPatientSearching(true)
    setPatientSearched(false)
    try {
      const data = await api.get('/api/patients', {
        q: patientQuery.trim(),
        limit: 10,
        offset: 0,
      })
      setPatientResults(data.items)
      setPatientSearched(true)
    } catch (err) {
      setModalError(err.message)
    } finally {
      setPatientSearching(false)
    }
  }

  const handleCreate = async (event) => {
    event.preventDefault()
    setModalError('')
    if (!selectedPatient) {
      setModalError('Выберите пациента из результатов поиска.')
      return
    }
    setSaving(true)
    try {
      await api.post('/api/exams', {
        patient_id: selectedPatient.id,
        doctor_id: Number(form.doctor_id),
        exam_type_id: Number(form.exam_type_id),
        planned_date: form.planned_date,
      })
      setModalOpen(false)
      setNotice(`Пациент ${selectedPatient.full_name} записан на осмотр.`)
      setReloadKey((key) => key + 1)
    } catch (err) {
      setModalError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const handleNoShow = async (exam) => {
    if (
      !window.confirm(
        `Отметить неявку пациента «${exam.patient.full_name}» на ${formatDate(exam.planned_date)}?`,
      )
    ) {
      return
    }
    setError('')
    setNotice('')
    try {
      await api.post(`/api/exams/${exam.id}/no-show`)
      setNotice('Неявка отмечена.')
      setReloadKey((key) => key + 1)
    } catch (err) {
      setError(err.message)
    }
  }

  const month = monthRange()

  return (
    <div>
      <PageHeader
        title="Расписание осмотров"
        subtitle="План диспансеризации и запись на профилактический осмотр по календарной дате."
        actions={
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => openCreate(prefillPatientId || '')}
          >
            {prefillPatientId ? 'Записать выбранного пациента' : 'Новый осмотр'}
          </button>
        }
      />
      <Alert type="success">{notice}</Alert>
      <Alert>{error}</Alert>

      <form className="filter-panel filter-grid" onSubmit={applyFilters}>
        <label className="field">
          <span className="field-label">Дата с</span>
          <input
            type="date"
            value={filters.date_from}
            onChange={updateFilter('date_from')}
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Дата по</span>
          <input
            type="date"
            value={filters.date_to}
            onChange={updateFilter('date_to')}
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Врач</span>
          <select value={filters.doctor_id} onChange={updateFilter('doctor_id')}>
            <option value="">Все врачи</option>
            {directories.doctors.map((doctor) => (
              <option key={doctor.id} value={doctor.id}>
                {doctor.full_name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">Вид осмотра</span>
          <select value={filters.exam_type_id} onChange={updateFilter('exam_type_id')}>
            <option value="">Все виды</option>
            {directories.examTypes.map((type) => (
              <option key={type.id} value={type.id}>
                {type.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">Статус</span>
          <select value={filters.exam_status_id} onChange={updateFilter('exam_status_id')}>
            <option value="">Все статусы</option>
            {directories.examStatuses.map((examStatus) => (
              <option key={examStatus.id} value={examStatus.id}>
                {examStatus.name}
              </option>
            ))}
          </select>
        </label>
        <div className="filter-actions filter-grid-actions">
          <button type="submit" className="btn btn-primary">
            Показать
          </button>
          <button type="button" className="btn btn-secondary" onClick={resetFilters}>
            Сбросить
          </button>
        </div>
        <div className="quick-periods">
          <button
            type="button"
            className="btn btn-link"
            onClick={() => setPeriod(todayISO(), todayISO())}
          >
            Сегодня
          </button>
          <button
            type="button"
            className="btn btn-link"
            onClick={() => setPeriod(month.date_from, month.date_to)}
          >
            Текущий месяц
          </button>
        </div>
      </form>

      {directories.examTypes.length === 0 && (
        <div className="info-panel">
          Виды осмотров не настроены. Администратор должен добавить их в разделе «Виды осмотров».
        </div>
      )}
      {directories.doctors.length === 0 && (
        <div className="info-panel">
          Профили врачей не созданы. Администратор должен добавить врачей в разделе «Врачи».
        </div>
      )}

      <div className="card table-card">
        {loading ? (
          <Loading />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Плановая дата</th>
                  <th>Пациент</th>
                  <th>Вид осмотра</th>
                  <th>Врач</th>
                  <th>Статус</th>
                  <th>Фактическая дата</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {exams.map((exam) => (
                  <tr key={exam.id}>
                    <td>{formatDate(exam.planned_date)}</td>
                    <td>
                      <Link to={`/patients/${exam.patient_id}`} className="table-link">
                        {exam.patient.full_name}
                      </Link>
                    </td>
                    <td>{exam.exam_type.name}</td>
                    <td>{exam.doctor.full_name}</td>
                    <td>
                      <StatusBadge tone={examStatusTone(exam.exam_status.name)}>
                        {exam.exam_status.name}
                      </StatusBadge>
                    </td>
                    <td>{formatDate(exam.actual_date)}</td>
                    <td className="table-actions">
                      <Link to={`/exams/${exam.id}`} className="btn btn-secondary btn-small">
                        Открыть
                      </Link>
                      {exam.exam_status.name === 'запланирован' && (
                        <button
                          type="button"
                          className="btn btn-danger-outline btn-small"
                          onClick={() => handleNoShow(exam)}
                        >
                          Неявка
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {exams.length === 0 && (
                  <tr>
                    <td colSpan={7} className="table-empty">
                      На выбранный период осмотры не запланированы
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
        <Modal title="Новый осмотр" onClose={() => setModalOpen(false)} wide>
          <form className="form-stack" onSubmit={handleCreate}>
            <Alert>{modalError}</Alert>

            <div className="patient-picker">
              <div className="field-label">Пациент</div>
              {selectedPatient ? (
                <div className="selected-patient">
                  <div>
                    <strong>{selectedPatient.full_name}</strong>
                    <div className="muted small-text">
                      Дата рождения: {formatDate(selectedPatient.birth_date)} · ОМС:{' '}
                      {selectedPatient.oms_policy}
                      {selectedPatient.phone ? ` · ${selectedPatient.phone}` : ''}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary btn-small"
                    onClick={() => setSelectedPatient(null)}
                  >
                    Выбрать другого
                  </button>
                </div>
              ) : (
                <>
                  <div className="search-row">
                    <input
                      type="text"
                      value={patientQuery}
                      onChange={(event) => setPatientQuery(event.target.value)}
                      placeholder="Фамилия, имя, ОМС, СНИЛС или телефон"
                      maxLength={100}
                      onKeyDown={(event) => {
                        if (event.key === 'Enter') {
                          event.preventDefault()
                          searchPatients()
                        }
                      }}
                    />
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={searchPatients}
                      disabled={patientSearching}
                    >
                      {patientSearching ? 'Поиск…' : 'Найти'}
                    </button>
                  </div>
                  {patientResults.length > 0 && (
                    <div className="patient-results">
                      {patientResults.map((patient) => (
                        <button
                          key={patient.id}
                          type="button"
                          className="patient-result"
                          onClick={() => {
                            setSelectedPatient(patient)
                            setPatientResults([])
                            setPatientSearched(false)
                          }}
                        >
                          <span>{patient.full_name}</span>
                          <span className="muted small-text">
                            {formatDate(patient.birth_date)} · ОМС {patient.oms_policy}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                  {patientSearched && patientResults.length === 0 && (
                    <div className="muted small-text">Пациенты не найдены.</div>
                  )}
                </>
              )}
            </div>

            <div className="form-grid form-grid-3">
              <label className="field">
                <span className="field-label">Врач</span>
                <select value={form.doctor_id} onChange={updateForm('doctor_id')} required>
                  <option value="">Выберите врача</option>
                  {directories.doctors.map((doctor) => (
                    <option key={doctor.id} value={doctor.id}>
                      {doctor.full_name} — {doctor.specialty.name}, каб.{' '}
                      {doctor.cabinet.cabinet_number}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span className="field-label">Вид осмотра</span>
                <select
                  value={form.exam_type_id}
                  onChange={updateForm('exam_type_id')}
                  required
                >
                  <option value="">Выберите вид осмотра</option>
                  {directories.examTypes.map((type) => (
                    <option key={type.id} value={type.id}>
                      {type.name} ({type.periodicity_months} мес.)
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span className="field-label">Плановая дата</span>
                <input
                  type="date"
                  value={form.planned_date}
                  onChange={updateForm('planned_date')}
                  required
                />
              </label>
            </div>
            <div className="info-panel">
              В схеме хранится только календарная дата осмотра, без времени. Выберите дату
              планового визита.
            </div>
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
                disabled={
                  saving ||
                  !selectedPatient ||
                  directories.doctors.length === 0 ||
                  directories.examTypes.length === 0
                }
              >
                {saving ? 'Сохранение…' : 'Записать на осмотр'}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}
