import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, downloadFile } from '../api'
import { Alert, EmptyState, Loading, StatusBadge } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import {
  ROLE_MEDWORKER,
  ROLE_REGISTRAR,
  assignmentStatusTone,
  emptyToNull,
  examStatusTone,
  formatDate,
  todayISO,
} from '../utils'

export default function ExamDetailPage() {
  const { examId } = useParams()
  const { user } = useAuth()
  const [exam, setExam] = useState(null)
  const [history, setHistory] = useState(null)
  const [directories, setDirectories] = useState({
    doctors: [],
    examTypes: [],
    services: [],
    assignmentStatuses: [],
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [reloadKey, setReloadKey] = useState(0)
  const [busy, setBusy] = useState(false)

  const [reschedule, setReschedule] = useState({
    doctor_id: '',
    exam_type_id: '',
    planned_date: '',
  })
  const [result, setResult] = useState({
    actual_date: todayISO(),
    conclusion: '',
    health_group: '',
    recommendations: '',
  })
  const [assignmentForm, setAssignmentForm] = useState({
    service_id: '',
    assigned_date: todayISO(),
    assignment_status_id: '',
  })
  const [pdfError, setPdfError] = useState('')
  const [downloading, setDownloading] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const [examData, doctorsData, examTypesData, servicesData, statusesData] =
          await Promise.all([
            api.get(`/api/exams/${examId}`),
            api.get('/api/doctors'),
            api.get('/api/directories/exam-types'),
            api.get('/api/directories/medical-services'),
            api.get('/api/directories/assignment-statuses'),
          ])
        const historyData = await api.get(`/api/patients/${examData.patient_id}/history`)
        if (cancelled) return
        setExam(examData)
        setHistory(historyData)
        setDirectories({
          doctors: doctorsData,
          examTypes: examTypesData,
          services: servicesData,
          assignmentStatuses: statusesData,
        })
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
  }, [examId, reloadKey])

  useEffect(() => {
    if (exam) {
      setReschedule({
        doctor_id: String(exam.doctor_id),
        exam_type_id: String(exam.exam_type_id),
        planned_date: exam.planned_date,
      })
    }
  }, [exam])

  const roleName = user.role.role_name
  const isRegistrar = roleName === ROLE_REGISTRAR
  const isMedworker = roleName === ROLE_MEDWORKER
  const backTo = isRegistrar ? '/schedule' : '/exams'

  const handleNoShow = async () => {
    if (!window.confirm('Отметить неявку пациента по этому осмотру?')) return
    setActionError('')
    setNotice('')
    setBusy(true)
    try {
      await api.post(`/api/exams/${examId}/no-show`)
      setNotice('Отмечена неявка пациента.')
      setReloadKey((key) => key + 1)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const handleReschedule = async (event) => {
    event.preventDefault()
    setActionError('')
    setNotice('')
    setBusy(true)
    try {
      await api.put(`/api/exams/${examId}`, {
        doctor_id: Number(reschedule.doctor_id),
        exam_type_id: Number(reschedule.exam_type_id),
        planned_date: reschedule.planned_date,
      })
      setNotice('Осмотр перенесён.')
      setReloadKey((key) => key + 1)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const handleComplete = async (event) => {
    event.preventDefault()
    setActionError('')
    setNotice('')
    setBusy(true)
    try {
      await api.post(`/api/exams/${examId}/complete`, {
        actual_date: result.actual_date,
        conclusion: result.conclusion.trim(),
        health_group: emptyToNull(result.health_group),
        recommendations: emptyToNull(result.recommendations),
      })
      setNotice('Осмотр закрыт, результаты сохранены.')
      setReloadKey((key) => key + 1)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const defaultAssignmentStatusId =
    directories.assignmentStatuses.find((status) => status.name === 'назначено')?.id ?? ''

  const handleAddAssignment = async (event) => {
    event.preventDefault()
    setActionError('')
    setNotice('')
    setBusy(true)
    const statusId =
      assignmentForm.assignment_status_id || defaultAssignmentStatusId
    try {
      await api.post('/api/assignments', {
        patient_id: exam.patient_id,
        service_id: Number(assignmentForm.service_id),
        assigned_date: emptyToNull(assignmentForm.assigned_date),
        assignment_status_id: statusId ? Number(statusId) : null,
      })
      setAssignmentForm({
        service_id: '',
        assigned_date: todayISO(),
        assignment_status_id: '',
      })
      setNotice('Назначение добавлено.')
      setReloadKey((key) => key + 1)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const handleToggleAssignment = async (assignment) => {
    const targetName =
      assignment.assignment_status.name === 'выполнено' ? 'назначено' : 'выполнено'
    const targetStatus = directories.assignmentStatuses.find(
      (status) => status.name === targetName,
    )
    if (!targetStatus) {
      setActionError(`Статус «${targetName}» не настроен в справочнике.`)
      return
    }
    setActionError('')
    setNotice('')
    setBusy(true)
    try {
      await api.put(`/api/assignments/${assignment.id}`, {
        service_id: assignment.service_id,
        assignment_status_id: targetStatus.id,
        assigned_date: assignment.assigned_date,
      })
      setNotice('Статус назначения изменён.')
      setReloadKey((key) => key + 1)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const handleDownloadPdf = async () => {
    setPdfError('')
    setDownloading(true)
    try {
      await downloadFile(
        `/api/patients/${exam.patient_id}/summary.pdf`,
        `patient_${exam.patient_id}_summary.pdf`,
      )
    } catch (err) {
      setPdfError(err.message)
    } finally {
      setDownloading(false)
    }
  }

  if (loading && !exam) return <Loading />
  if (error) {
    return (
      <div>
        <Alert>{error}</Alert>
        <Link to={backTo} className="btn btn-secondary">
          Назад
        </Link>
      </div>
    )
  }
  if (!exam) return null

  const statusName = exam.exam_status.name
  const isPlanned = statusName === 'запланирован'
  const patient = history?.patient || exam.patient
  const assignments = history?.assignments || []

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Осмотр №{exam.id}</h1>
          <p className="page-subtitle">
            {exam.exam_type.name} · {formatDate(exam.planned_date)}
          </p>
        </div>
        <div className="page-actions">
          <Link to={backTo} className="btn btn-secondary">
            Назад
          </Link>
          <Link to={`/patients/${exam.patient_id}`} className="btn btn-secondary">
            Карточка пациента
          </Link>
          {isMedworker && (
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleDownloadPdf}
              disabled={downloading}
            >
              {downloading ? 'Формирование PDF…' : 'Скачать выписку PDF'}
            </button>
          )}
        </div>
      </div>

      <Alert type="success">{notice}</Alert>
      <Alert>{actionError || pdfError}</Alert>

      <section className="card detail-card">
        <div className="card-header">
          <h2>Сведения об осмотре</h2>
          <StatusBadge tone={examStatusTone(statusName)}>{statusName}</StatusBadge>
        </div>
        <dl className="detail-list detail-list-wide">
          <div>
            <dt>Пациент</dt>
            <dd>
              <Link to={`/patients/${exam.patient_id}`} className="table-link">
                {patient.full_name}
              </Link>
            </dd>
          </div>
          <div>
            <dt>Дата рождения</dt>
            <dd>{formatDate(patient.birth_date)}</dd>
          </div>
          <div>
            <dt>Полис ОМС</dt>
            <dd>{patient.oms_policy || '—'}</dd>
          </div>
          <div>
            <dt>Телефон</dt>
            <dd>{patient.phone || '—'}</dd>
          </div>
          <div>
            <dt>Вид осмотра</dt>
            <dd>{exam.exam_type.name}</dd>
          </div>
          <div>
            <dt>Плановая дата</dt>
            <dd>{formatDate(exam.planned_date)}</dd>
          </div>
          <div>
            <dt>Фактическая дата</dt>
            <dd>{formatDate(exam.actual_date)}</dd>
          </div>
          <div>
            <dt>Врач</dt>
            <dd>
              {exam.doctor.full_name}
              <div className="muted small-text">
                {exam.doctor.specialty.name}, каб. {exam.doctor.cabinet.cabinet_number}
                {exam.doctor.cabinet.location ? ` (${exam.doctor.cabinet.location})` : ''}
              </div>
            </dd>
          </div>
        </dl>
      </section>

      {!isPlanned && (
        <section className="card detail-card">
          <h2>Результаты осмотра</h2>
          <dl className="detail-list">
            <div>
              <dt>Заключение</dt>
              <dd>{exam.conclusion || '—'}</dd>
            </div>
            <div>
              <dt>Группа здоровья</dt>
              <dd>{exam.health_group || '—'}</dd>
            </div>
            <div>
              <dt>Рекомендации</dt>
              <dd>{exam.recommendations || '—'}</dd>
            </div>
          </dl>
          {statusName === 'неявка' && (
            <p className="muted">Пациент не явился на осмотр. Результаты не вносились.</p>
          )}
        </section>
      )}

      {isRegistrar && isPlanned && (
        <section className="card detail-card">
          <h2>Планирование</h2>
          <form className="form-stack" onSubmit={handleReschedule}>
            <div className="form-grid form-grid-3">
              <label className="field">
                <span className="field-label">Врач</span>
                <select
                  value={reschedule.doctor_id}
                  onChange={(event) =>
                    setReschedule((current) => ({ ...current, doctor_id: event.target.value }))
                  }
                  required
                >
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
                  value={reschedule.exam_type_id}
                  onChange={(event) =>
                    setReschedule((current) => ({
                      ...current,
                      exam_type_id: event.target.value,
                    }))
                  }
                  required
                >
                  {directories.examTypes.map((type) => (
                    <option key={type.id} value={type.id}>
                      {type.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span className="field-label">Плановая дата</span>
                <input
                  type="date"
                  value={reschedule.planned_date}
                  onChange={(event) =>
                    setReschedule((current) => ({
                      ...current,
                      planned_date: event.target.value,
                    }))
                  }
                  required
                />
              </label>
            </div>
            <div className="form-actions form-actions-between">
              <button
                type="button"
                className="btn btn-danger-outline"
                onClick={handleNoShow}
                disabled={busy}
              >
                Отметить неявку
              </button>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Сохранить изменения
              </button>
            </div>
          </form>
        </section>
      )}

      {isMedworker && isPlanned && (
        <section className="card detail-card">
          <h2>Закрытие осмотра</h2>
          <form className="form-stack" onSubmit={handleComplete}>
            <div className="form-grid">
              <label className="field">
                <span className="field-label">Фактическая дата</span>
                <input
                  type="date"
                  value={result.actual_date}
                  onChange={(event) =>
                    setResult((current) => ({ ...current, actual_date: event.target.value }))
                  }
                  required
                />
              </label>
              <label className="field">
                <span className="field-label">Группа здоровья</span>
                <input
                  type="text"
                  value={result.health_group}
                  onChange={(event) =>
                    setResult((current) => ({
                      ...current,
                      health_group: event.target.value,
                    }))
                  }
                  maxLength={50}
                  placeholder="Необязательно"
                />
              </label>
              <label className="field field-full">
                <span className="field-label">Заключение</span>
                <textarea
                  value={result.conclusion}
                  onChange={(event) =>
                    setResult((current) => ({ ...current, conclusion: event.target.value }))
                  }
                  rows={3}
                  required
                />
              </label>
              <label className="field field-full">
                <span className="field-label">Рекомендации</span>
                <textarea
                  value={result.recommendations}
                  onChange={(event) =>
                    setResult((current) => ({
                      ...current,
                      recommendations: event.target.value,
                    }))
                  }
                  rows={3}
                />
              </label>
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Закрыть осмотр
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="card table-card section-card">
        <div className="card-header">
          <h2>Назначения анализов и процедур</h2>
          <span className="muted">Всего: {assignments.length}</span>
        </div>

        {isMedworker && statusName !== 'неявка' && (
          <form className="inline-form" onSubmit={handleAddAssignment}>
            <label className="field">
              <span className="field-label">Услуга</span>
              <select
                value={assignmentForm.service_id}
                onChange={(event) =>
                  setAssignmentForm((current) => ({
                    ...current,
                    service_id: event.target.value,
                  }))
                }
                required
              >
                <option value="">Выберите анализ или процедуру</option>
                {directories.services.map((service) => (
                  <option key={service.id} value={service.id}>
                    {service.service_code}
                    {service.name ? ` — ${service.name}` : ''} ({service.service_type.name},{' '}
                    {service.execution_days} дн.)
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span className="field-label">Дата назначения</span>
              <input
                type="date"
                value={assignmentForm.assigned_date}
                onChange={(event) =>
                  setAssignmentForm((current) => ({
                    ...current,
                    assigned_date: event.target.value,
                  }))
                }
              />
            </label>
            <label className="field">
              <span className="field-label">Статус</span>
              <select
                value={
                  assignmentForm.assignment_status_id || String(defaultAssignmentStatusId)
                }
                onChange={(event) =>
                  setAssignmentForm((current) => ({
                    ...current,
                    assignment_status_id: event.target.value,
                  }))
                }
                required
              >
                {directories.assignmentStatuses.map((status) => (
                  <option key={status.id} value={status.id}>
                    {status.name}
                  </option>
                ))}
              </select>
            </label>
            <div className="inline-form-action">
              <button
                type="submit"
                className="btn btn-primary"
                disabled={busy || directories.services.length === 0}
              >
                Назначить
              </button>
            </div>
          </form>
        )}
        {isMedworker && directories.services.length === 0 && (
          <div className="info-panel">
            Справочник медицинских услуг пуст. Администратор должен добавить анализы и процедуры.
          </div>
        )}

        {assignments.length === 0 ? (
          <EmptyState>Назначения ещё не созданы.</EmptyState>
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Дата</th>
                  <th>Услуга</th>
                  <th>Тип</th>
                  <th>Врач</th>
                  <th>Срок, дней</th>
                  <th>Статус</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {assignments.map((assignment) => (
                  <tr key={assignment.id}>
                    <td>{formatDate(assignment.assigned_date)}</td>
                    <td>
                      {assignment.service.service_code}
                      {assignment.service.name ? ` — ${assignment.service.name}` : ''}
                    </td>
                    <td>{assignment.service.service_type.name}</td>
                    <td>{assignment.doctor.full_name}</td>
                    <td>{assignment.service.execution_days}</td>
                    <td>
                      <StatusBadge
                        tone={assignmentStatusTone(assignment.assignment_status.name)}
                      >
                        {assignment.assignment_status.name}
                      </StatusBadge>
                    </td>
                    <td>
                      {isMedworker && assignment.doctor.user_id === user.id ? (
                        <button
                          type="button"
                          className="btn btn-secondary btn-small"
                          onClick={() => handleToggleAssignment(assignment)}
                          disabled={busy}
                        >
                          {assignment.assignment_status.name === 'выполнено'
                            ? 'Вернуть в работу'
                            : 'Отметить выполненным'}
                        </button>
                      ) : (
                        <span className="muted">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
