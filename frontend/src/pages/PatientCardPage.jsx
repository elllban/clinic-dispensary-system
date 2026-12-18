import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, downloadFile } from '../api'
import { Alert, EmptyState, Loading, PageHeader, StatusBadge } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import {
  ROLE_MEDWORKER,
  ROLE_REGISTRAR,
  assignmentStatusTone,
  examStatusTone,
  formatDate,
} from '../utils'

export default function PatientCardPage() {
  const { patientId } = useParams()
  const { user } = useAuth()
  const [history, setHistory] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [pdfError, setPdfError] = useState('')
  const [downloading, setDownloading] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const data = await api.get(`/api/patients/${patientId}/history`)
        if (!cancelled) setHistory(data)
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
  }, [patientId])

  const roleName = user.role.role_name
  const isRegistrar = roleName === ROLE_REGISTRAR
  const isMedworker = roleName === ROLE_MEDWORKER

  const handleDownloadPdf = async () => {
    setPdfError('')
    setDownloading(true)
    try {
      await downloadFile(
        `/api/patients/${patientId}/summary.pdf`,
        `patient_${patientId}_summary.pdf`,
      )
    } catch (err) {
      setPdfError(err.message)
    } finally {
      setDownloading(false)
    }
  }

  if (loading) return <Loading />
  if (error) {
    return (
      <div>
        <Alert>{error}</Alert>
        <Link to="/patients" className="btn btn-secondary">
          К списку пациентов
        </Link>
      </div>
    )
  }
  if (!history) return null

  const { patient, exams, assignments } = history

  return (
    <div>
      <PageHeader
        title={patient.full_name}
        subtitle="Карточка пациента, история осмотров и назначений."
        actions={
          <>
            <Link to="/patients" className="btn btn-secondary">
              К списку пациентов
            </Link>
            {isRegistrar && (
              <Link
                to={`/schedule?patient_id=${patient.id}`}
                className="btn btn-primary"
              >
                Записать на осмотр
              </Link>
            )}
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
          </>
        }
      />
      <Alert>{pdfError}</Alert>

      <div className="detail-grid">
        <section className="card detail-card">
          <h2>Данные пациента</h2>
          <dl className="detail-list">
            <div>
              <dt>ФИО</dt>
              <dd>{patient.full_name}</dd>
            </div>
            <div>
              <dt>Дата рождения</dt>
              <dd>{formatDate(patient.birth_date)}</dd>
            </div>
            <div>
              <dt>Пол</dt>
              <dd>{patient.sex}</dd>
            </div>
            <div>
              <dt>Полис ОМС</dt>
              <dd>{patient.oms_policy}</dd>
            </div>
            <div>
              <dt>СНИЛС</dt>
              <dd>{patient.snils || '—'}</dd>
            </div>
            <div>
              <dt>Телефон</dt>
              <dd>{patient.phone || '—'}</dd>
            </div>
            <div>
              <dt>Email</dt>
              <dd>{patient.email || '—'}</dd>
            </div>
            <div>
              <dt>Адрес</dt>
              <dd>{patient.address || '—'}</dd>
            </div>
          </dl>
        </section>
      </div>

      <section className="card table-card section-card">
        <div className="card-header">
          <h2>Осмотры</h2>
          <span className="muted">Всего: {exams.length}</span>
        </div>
        {exams.length === 0 ? (
          <EmptyState>У пациента пока нет осмотров.</EmptyState>
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Плановая дата</th>
                  <th>Фактическая дата</th>
                  <th>Вид осмотра</th>
                  <th>Врач</th>
                  <th>Статус</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {exams.map((exam) => (
                  <tr key={exam.id}>
                    <td>{formatDate(exam.planned_date)}</td>
                    <td>{formatDate(exam.actual_date)}</td>
                    <td>{exam.exam_type.name}</td>
                    <td>{exam.doctor.full_name}</td>
                    <td>
                      <StatusBadge tone={examStatusTone(exam.exam_status.name)}>
                        {exam.exam_status.name}
                      </StatusBadge>
                    </td>
                    <td>
                      <Link
                        to={`/exams/${exam.id}`}
                        className="btn btn-secondary btn-small"
                      >
                        Открыть
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card table-card section-card">
        <div className="card-header">
          <h2>Назначения анализов и процедур</h2>
          <span className="muted">Всего: {assignments.length}</span>
        </div>
        {assignments.length === 0 ? (
          <EmptyState>У пациента пока нет назначений.</EmptyState>
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Дата назначения</th>
                  <th>Услуга</th>
                  <th>Тип</th>
                  <th>Врач</th>
                  <th>Срок, дней</th>
                  <th>Статус</th>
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
