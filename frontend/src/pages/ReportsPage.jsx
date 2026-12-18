import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, downloadFile } from '../api'
import {
  Alert,
  Loading,
  PageHeader,
  Pagination,
  StatusBadge,
} from '../components/ui'
import {
  assignmentStatusTone,
  dueStatusLabel,
  examStatusTone,
  formatDate,
  monthRange,
} from '../utils'

const LIMIT = 50

const TABS = [
  { key: 'due', label: 'Подлежащие диспансеризации' },
  { key: 'exams', label: 'Осмотры за период' },
  { key: 'assignments', label: 'Назначения за период' },
]

function dueTone(status) {
  if (status === 'overdue') return 'danger'
  if (status === 'due') return 'info'
  return 'neutral'
}

function DueReport({ examTypes }) {
  const defaultTypeId = String(
    examTypes.find((type) => type.name === 'Диспансеризация')?.id ??
      examTypes[0]?.id ??
      '',
  )
  const [form, setForm] = useState(() => ({
    ...monthRange(),
    exam_type_id: defaultTypeId,
  }))
  const [applied, setApplied] = useState(() => ({
    ...monthRange(),
    exam_type_id: defaultTypeId,
  }))
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [pdfLoading, setPdfLoading] = useState(false)
  const [pdfError, setPdfError] = useState('')

  useEffect(() => {
    if (examTypes.length === 0) {
      setLoading(false)
      return undefined
    }
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const data = await api.get('/api/reports/due-dispensary', {
          ...applied,
          limit: LIMIT,
          offset,
        })
        if (!cancelled) {
          setItems(data.items)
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
  }, [applied, offset, examTypes])

  const handleSubmit = (event) => {
    event.preventDefault()
    setOffset(0)
    setApplied({ ...form })
  }

  const handleDownloadPdf = async () => {
    setPdfError('')
    setPdfLoading(true)
    try {
      await downloadFile(
        '/api/reports/due-dispensary/pdf',
        `due_dispensary_report_${applied.date_from}_${applied.date_to}.pdf`,
        applied,
      )
    } catch (err) {
      setPdfError(err.message)
    } finally {
      setPdfLoading(false)
    }
  }

  if (examTypes.length === 0) {
    return (
      <div className="info-panel">
        Виды осмотров не настроены. Администратор должен добавить вид осмотра
        «Диспансеризация» с периодичностью в справочнике видов осмотров.
      </div>
    )
  }

  return (
    <div>
      <Alert>{error}</Alert>
      <Alert>{pdfError}</Alert>
      <form className="filter-panel filter-grid" onSubmit={handleSubmit}>
        <label className="field">
          <span className="field-label">Период с</span>
          <input
            type="date"
            value={form.date_from}
            onChange={(event) =>
              setForm((current) => ({ ...current, date_from: event.target.value }))
            }
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Период по</span>
          <input
            type="date"
            value={form.date_to}
            onChange={(event) =>
              setForm((current) => ({ ...current, date_to: event.target.value }))
            }
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Вид осмотра</span>
          <select
            value={form.exam_type_id}
            onChange={(event) =>
              setForm((current) => ({ ...current, exam_type_id: event.target.value }))
            }
          >
            {examTypes.map((type) => (
              <option key={type.id} value={type.id}>
                {type.name} ({type.periodicity_months} мес.)
              </option>
            ))}
          </select>
        </label>
        <div className="filter-actions filter-grid-actions">
          <button type="submit" className="btn btn-primary">
            Сформировать
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleDownloadPdf}
            disabled={pdfLoading}
          >
            {pdfLoading ? 'Формирование PDF…' : 'Скачать PDF'}
          </button>
        </div>
      </form>

      <div className="summary-line">
        <span>
          Подлежит осмотру в периоде или имеет просрочку: <strong>{total}</strong>
        </span>
        <span className="muted">
          Период: {formatDate(applied.date_from)} — {formatDate(applied.date_to)}
        </span>
      </div>

      <div className="card table-card">
        {loading ? (
          <Loading />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Пациент</th>
                  <th>Дата рождения</th>
                  <th>Полис ОМС</th>
                  <th>Телефон</th>
                  <th>Последний осмотр</th>
                  <th>Следующая дата</th>
                  <th>Статус</th>
                  <th>Плановый осмотр</th>
                  <th>Врач</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.patient.id}>
                    <td>
                      <Link to={`/patients/${item.patient.id}`} className="table-link">
                        {item.patient.full_name}
                      </Link>
                    </td>
                    <td>{formatDate(item.patient.birth_date)}</td>
                    <td>{item.patient.oms_policy}</td>
                    <td>{item.patient.phone || '—'}</td>
                    <td>{formatDate(item.last_exam_date)}</td>
                    <td>{formatDate(item.next_due_date)}</td>
                    <td>
                      <StatusBadge tone={dueTone(item.status)}>
                        {dueStatusLabel(item.status)}
                      </StatusBadge>
                    </td>
                    <td>{formatDate(item.planned_exam_date)}</td>
                    <td>{item.planned_doctor_name || '—'}</td>
                  </tr>
                ))}
                {items.length === 0 && (
                  <tr>
                    <td colSpan={9} className="table-empty">
                      Пациенты, подлежащие осмотру в выбранном периоде, не найдены
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
        <Pagination offset={offset} limit={LIMIT} total={total} onChange={setOffset} />
      </div>
    </div>
  )
}

function ExamsReport({ examTypes, doctors }) {
  const [form, setForm] = useState(() => ({
    ...monthRange(),
    exam_type_id: '',
    doctor_id: '',
  }))
  const [applied, setApplied] = useState(() => ({
    ...monthRange(),
    exam_type_id: '',
    doctor_id: '',
  }))
  const [report, setReport] = useState(null)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [pdfLoading, setPdfLoading] = useState(false)
  const [pdfError, setPdfError] = useState('')

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const data = await api.get('/api/reports/exams', {
          ...applied,
          limit: LIMIT,
          offset,
        })
        if (!cancelled) setReport(data)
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
  }, [applied, offset])

  const handleSubmit = (event) => {
    event.preventDefault()
    setOffset(0)
    setApplied({ ...form })
  }

  const handleDownloadPdf = async () => {
    setPdfError('')
    setPdfLoading(true)
    try {
      await downloadFile(
        '/api/reports/exams/pdf',
        `exams_report_${applied.date_from}_${applied.date_to}.pdf`,
        applied,
      )
    } catch (err) {
      setPdfError(err.message)
    } finally {
      setPdfLoading(false)
    }
  }

  const summary = report?.summary

  return (
    <div>
      <Alert>{error}</Alert>
      <Alert>{pdfError}</Alert>
      <form className="filter-panel filter-grid" onSubmit={handleSubmit}>
        <label className="field">
          <span className="field-label">Период с</span>
          <input
            type="date"
            value={form.date_from}
            onChange={(event) =>
              setForm((current) => ({ ...current, date_from: event.target.value }))
            }
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Период по</span>
          <input
            type="date"
            value={form.date_to}
            onChange={(event) =>
              setForm((current) => ({ ...current, date_to: event.target.value }))
            }
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Вид осмотра</span>
          <select
            value={form.exam_type_id}
            onChange={(event) =>
              setForm((current) => ({ ...current, exam_type_id: event.target.value }))
            }
          >
            <option value="">Все виды</option>
            {examTypes.map((type) => (
              <option key={type.id} value={type.id}>
                {type.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">Врач</span>
          <select
            value={form.doctor_id}
            onChange={(event) =>
              setForm((current) => ({ ...current, doctor_id: event.target.value }))
            }
          >
            <option value="">Все врачи</option>
            {doctors.map((doctor) => (
              <option key={doctor.id} value={doctor.id}>
                {doctor.full_name}
              </option>
            ))}
          </select>
        </label>
        <div className="filter-actions filter-grid-actions">
          <button type="submit" className="btn btn-primary">
            Сформировать
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleDownloadPdf}
            disabled={pdfLoading}
          >
            {pdfLoading ? 'Формирование PDF…' : 'Скачать PDF'}
          </button>
        </div>
      </form>

      {summary && (
        <div className="stat-grid">
          <div className="stat-card">
            <div className="stat-label">Всего осмотров</div>
            <div className="stat-value">{summary.total}</div>
          </div>
          <div className="stat-card stat-success">
            <div className="stat-label">Завершено</div>
            <div className="stat-value">{summary.completed}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Не завершено</div>
            <div className="stat-value">{summary.unfinished}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Запланировано</div>
            <div className="stat-value">{summary.planned}</div>
          </div>
          <div className="stat-card stat-danger">
            <div className="stat-label">Неявок</div>
            <div className="stat-value">{summary.no_show}</div>
          </div>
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
                  <th>Фактическая дата</th>
                  <th>Пациент</th>
                  <th>Вид осмотра</th>
                  <th>Врач</th>
                  <th>Статус</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {(report?.items || []).map((exam) => (
                  <tr key={exam.id}>
                    <td>{formatDate(exam.planned_date)}</td>
                    <td>{formatDate(exam.actual_date)}</td>
                    <td>{exam.patient.full_name}</td>
                    <td>{exam.exam_type.name}</td>
                    <td>{exam.doctor.full_name}</td>
                    <td>
                      <StatusBadge tone={examStatusTone(exam.exam_status.name)}>
                        {exam.exam_status.name}
                      </StatusBadge>
                    </td>
                    <td>
                      <Link to={`/exams/${exam.id}`} className="btn btn-secondary btn-small">
                        Открыть
                      </Link>
                    </td>
                  </tr>
                ))}
                {(report?.items || []).length === 0 && (
                  <tr>
                    <td colSpan={7} className="table-empty">
                      За выбранный период осмотры не найдены
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
        <Pagination
          offset={offset}
          limit={LIMIT}
          total={report?.total || 0}
          onChange={setOffset}
        />
      </div>
    </div>
  )
}

function AssignmentsReport({ serviceTypes, assignmentStatuses, doctors }) {
  const [form, setForm] = useState(() => ({
    ...monthRange(),
    doctor_id: '',
    service_type_id: '',
    assignment_status_id: '',
  }))
  const [applied, setApplied] = useState(() => ({
    ...monthRange(),
    doctor_id: '',
    service_type_id: '',
    assignment_status_id: '',
  }))
  const [report, setReport] = useState(null)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [pdfLoading, setPdfLoading] = useState(false)
  const [pdfError, setPdfError] = useState('')

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const data = await api.get('/api/reports/assignments', {
          ...applied,
          limit: LIMIT,
          offset,
        })
        if (!cancelled) setReport(data)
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
  }, [applied, offset])

  const handleSubmit = (event) => {
    event.preventDefault()
    setOffset(0)
    setApplied({ ...form })
  }

  const handleDownloadPdf = async () => {
    setPdfError('')
    setPdfLoading(true)
    try {
      await downloadFile(
        '/api/reports/assignments/pdf',
        `assignments_report_${applied.date_from}_${applied.date_to}.pdf`,
        applied,
      )
    } catch (err) {
      setPdfError(err.message)
    } finally {
      setPdfLoading(false)
    }
  }

  const summary = report?.summary

  return (
    <div>
      <Alert>{error}</Alert>
      <Alert>{pdfError}</Alert>
      <form className="filter-panel filter-grid" onSubmit={handleSubmit}>
        <label className="field">
          <span className="field-label">Период с</span>
          <input
            type="date"
            value={form.date_from}
            onChange={(event) =>
              setForm((current) => ({ ...current, date_from: event.target.value }))
            }
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Период по</span>
          <input
            type="date"
            value={form.date_to}
            onChange={(event) =>
              setForm((current) => ({ ...current, date_to: event.target.value }))
            }
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Врач</span>
          <select
            value={form.doctor_id}
            onChange={(event) =>
              setForm((current) => ({ ...current, doctor_id: event.target.value }))
            }
          >
            <option value="">Все врачи</option>
            {doctors.map((doctor) => (
              <option key={doctor.id} value={doctor.id}>
                {doctor.full_name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">Тип услуги</span>
          <select
            value={form.service_type_id}
            onChange={(event) =>
              setForm((current) => ({ ...current, service_type_id: event.target.value }))
            }
          >
            <option value="">Все типы</option>
            {serviceTypes.map((type) => (
              <option key={type.id} value={type.id}>
                {type.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">Статус назначения</span>
          <select
            value={form.assignment_status_id}
            onChange={(event) =>
              setForm((current) => ({
                ...current,
                assignment_status_id: event.target.value,
              }))
            }
          >
            <option value="">Все статусы</option>
            {assignmentStatuses.map((status) => (
              <option key={status.id} value={status.id}>
                {status.name}
              </option>
            ))}
          </select>
        </label>
        <div className="filter-actions filter-grid-actions">
          <button type="submit" className="btn btn-primary">
            Сформировать
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleDownloadPdf}
            disabled={pdfLoading}
          >
            {pdfLoading ? 'Формирование PDF…' : 'Скачать PDF'}
          </button>
        </div>
      </form>

      {summary && (
        <>
          <div className="summary-line">
            <span>
              Назначений за период: <strong>{summary.total}</strong>
            </span>
            <span className="summary-badges">
              {summary.by_status.map((status) => (
                <StatusBadge key={status.status_id} tone={assignmentStatusTone(status.status_name)}>
                  {status.status_name}: {status.count}
                </StatusBadge>
              ))}
            </span>
          </div>
          {summary.undated_count > 0 && (
            <div className="info-panel">
              Назначений без даты вне выбранного периода: <strong>{summary.undated_count}</strong>.
              Они не включены в список за период, но сохранены в базе данных.
            </div>
          )}
        </>
      )}

      <div className="card table-card">
        {loading ? (
          <Loading />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Дата назначения</th>
                  <th>Пациент</th>
                  <th>Услуга</th>
                  <th>Тип услуги</th>
                  <th>Врач</th>
                  <th>Срок, дней</th>
                  <th>Статус</th>
                </tr>
              </thead>
              <tbody>
                {(report?.items || []).map((assignment) => (
                  <tr key={assignment.id}>
                    <td>{formatDate(assignment.assigned_date)}</td>
                    <td>{assignment.patient.full_name}</td>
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
                {(report?.items || []).length === 0 && (
                  <tr>
                    <td colSpan={7} className="table-empty">
                      За выбранный период назначения не найдены
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
        <Pagination
          offset={offset}
          limit={LIMIT}
          total={report?.total || 0}
          onChange={setOffset}
        />
      </div>
    </div>
  )
}

export default function ReportsPage() {
  const [tab, setTab] = useState('due')
  const [directories, setDirectories] = useState({
    examTypes: [],
    doctors: [],
    serviceTypes: [],
    assignmentStatuses: [],
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const [examTypes, doctors, serviceTypes, assignmentStatuses] = await Promise.all([
          api.get('/api/directories/exam-types'),
          api.get('/api/doctors'),
          api.get('/api/directories/service-types'),
          api.get('/api/directories/assignment-statuses'),
        ])
        if (!cancelled) {
          setDirectories({ examTypes, doctors, serviceTypes, assignmentStatuses })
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
  }, [])

  return (
    <div>
      <PageHeader
        title="Отчёты"
        subtitle="Аналитические выборки по диспансеризации, осмотрам и назначениям."
      />
      <Alert>{error}</Alert>
      <div className="tabs" role="tablist" aria-label="Виды отчётов">
        {TABS.map((item) => (
          <button
            key={item.key}
            type="button"
            role="tab"
            aria-selected={tab === item.key}
            className={`tab ${tab === item.key ? 'tab-active' : ''}`}
            onClick={() => setTab(item.key)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {loading ? (
        <Loading />
      ) : tab === 'due' ? (
        <DueReport examTypes={directories.examTypes} />
      ) : tab === 'exams' ? (
        <ExamsReport
          examTypes={directories.examTypes}
          doctors={directories.doctors}
        />
      ) : (
        <AssignmentsReport
          serviceTypes={directories.serviceTypes}
          assignmentStatuses={directories.assignmentStatuses}
          doctors={directories.doctors}
        />
      )}
    </div>
  )
}
