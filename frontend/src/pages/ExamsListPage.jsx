import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import {
  Alert,
  Loading,
  PageHeader,
  Pagination,
  StatusBadge,
} from '../components/ui'
import { examStatusTone, formatDate, monthRange, todayISO } from '../utils'

const LIMIT = 20

function defaultFilters() {
  return { date_from: todayISO(), date_to: todayISO(), exam_status_id: '' }
}

export default function ExamsListPage() {
  const [exams, setExams] = useState([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [statuses, setStatuses] = useState([])
  const [filters, setFilters] = useState(defaultFilters)
  const [applied, setApplied] = useState(defaultFilters)

  useEffect(() => {
    let cancelled = false
    api
      .get('/api/directories/exam-statuses')
      .then((data) => {
        if (!cancelled) setStatuses(data)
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
  }, [applied, offset])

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

  const month = monthRange()

  return (
    <div>
      <PageHeader
        title="Мои осмотры"
        subtitle="Осмотры, назначенные текущему врачу, на день или период."
      />
      <Alert>{error}</Alert>

      <form className="filter-panel filter-grid" onSubmit={applyFilters}>
        <label className="field">
          <span className="field-label">Дата с</span>
          <input
            type="date"
            value={filters.date_from}
            onChange={(event) =>
              setFilters((current) => ({ ...current, date_from: event.target.value }))
            }
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Дата по</span>
          <input
            type="date"
            value={filters.date_to}
            onChange={(event) =>
              setFilters((current) => ({ ...current, date_to: event.target.value }))
            }
            required
          />
        </label>
        <label className="field">
          <span className="field-label">Статус</span>
          <select
            value={filters.exam_status_id}
            onChange={(event) =>
              setFilters((current) => ({ ...current, exam_status_id: event.target.value }))
            }
          >
            <option value="">Все статусы</option>
            {statuses.map((examStatus) => (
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
                    <td>
                      <StatusBadge tone={examStatusTone(exam.exam_status.name)}>
                        {exam.exam_status.name}
                      </StatusBadge>
                    </td>
                    <td>{formatDate(exam.actual_date)}</td>
                    <td>
                      <Link to={`/exams/${exam.id}`} className="btn btn-primary btn-small">
                        Открыть
                      </Link>
                    </td>
                  </tr>
                ))}
                {exams.length === 0 && (
                  <tr>
                    <td colSpan={6} className="table-empty">
                      На выбранный период осмотры не назначены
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
