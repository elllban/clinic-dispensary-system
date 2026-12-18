import { useEffect, useState } from 'react'
import { api } from '../api'
import { Alert, Loading, Modal, PageHeader } from '../components/ui'
import { emptyToNull } from '../utils'

function buildInitialForm(fields, item = null) {
  const result = {}
  fields.forEach((field) => {
    const raw = item ? item[field.name] : (field.defaultValue ?? '')
    result[field.name] = raw === null || raw === undefined ? '' : String(raw)
  })
  return result
}

function SimpleDirectory({ title, subtitle, endpoint, fields, columns }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState({})
  const [modalError, setModalError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const data = await api.get(endpoint)
        if (!cancelled) setItems(data)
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
  }, [endpoint, reloadKey])

  const openCreate = () => {
    setEditing(null)
    setForm(buildInitialForm(fields))
    setModalError('')
    setModalOpen(true)
  }

  const openEdit = (item) => {
    setEditing(item)
    setForm(buildInitialForm(fields, item))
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
    const payload = {}
    fields.forEach((field) => {
      const value = form[field.name] ?? ''
      const numeric = field.type === 'number' || field.valueType === 'number'
      if (numeric) {
        payload[field.name] = value === '' ? null : Number(value)
      } else if (field.required) {
        payload[field.name] = String(value).trim()
      } else {
        payload[field.name] = emptyToNull(value)
      }
    })
    try {
      if (editing) {
        await api.put(`${endpoint}/${editing.id}`, payload)
      } else {
        await api.post(endpoint, payload)
      }
      setModalOpen(false)
      setReloadKey((key) => key + 1)
    } catch (err) {
      setModalError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (item) => {
    if (!window.confirm('Удалить запись справочника? Если она используется, удаление будет запрещено.')) {
      return
    }
    setError('')
    try {
      await api.delete(`${endpoint}/${item.id}`)
      setReloadKey((key) => key + 1)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <PageHeader
        title={title}
        subtitle={subtitle}
        actions={
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            Добавить запись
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
                  {columns.map((column) => (
                    <th key={column.label}>{column.label}</th>
                  ))}
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    {columns.map((column) => (
                      <td key={column.label}>{column.render(item)}</td>
                    ))}
                    <td className="table-actions">
                      <button
                        type="button"
                        className="btn btn-secondary btn-small"
                        onClick={() => openEdit(item)}
                      >
                        Изменить
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger-outline btn-small"
                        onClick={() => handleDelete(item)}
                      >
                        Удалить
                      </button>
                    </td>
                  </tr>
                ))}
                {items.length === 0 && (
                  <tr>
                    <td colSpan={columns.length + 1} className="table-empty">
                      Справочник пуст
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
          title={editing ? 'Изменение записи' : 'Новая запись'}
          onClose={() => setModalOpen(false)}
        >
          <form className="form-stack" onSubmit={handleSave}>
            <Alert>{modalError}</Alert>
            <div className={fields.length > 1 ? 'form-grid' : ''}>
              {fields.map((field) => (
                <label
                  key={field.name}
                  className={`field ${field.fullWidth ? 'field-full' : ''}`}
                >
                  <span className="field-label">{field.label}</span>
                  {field.type === 'select' ? (
                    <select
                      value={form[field.name] ?? ''}
                      onChange={updateField(field.name)}
                      required={field.required}
                    >
                      <option value="">Выберите значение</option>
                      {field.options.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  ) : field.type === 'textarea' ? (
                    <textarea
                      value={form[field.name] ?? ''}
                      onChange={updateField(field.name)}
                      maxLength={field.maxLength}
                      rows={3}
                      required={field.required}
                    />
                  ) : (
                    <input
                      type={field.type === 'number' ? 'number' : 'text'}
                      value={form[field.name] ?? ''}
                      onChange={updateField(field.name)}
                      min={field.min}
                      max={field.max}
                      maxLength={field.type === 'number' ? undefined : field.maxLength}
                      required={field.required}
                      placeholder={field.placeholder}
                    />
                  )}
                </label>
              ))}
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

export function SpecialtiesPage() {
  return (
    <SimpleDirectory
      title="Специальности"
      subtitle="Справочник специальностей врачей."
      endpoint="/api/directories/specialties"
      fields={[
        { name: 'name', label: 'Наименование', required: true, maxLength: 120 },
      ]}
      columns={[{ label: 'Наименование', render: (item) => item.name }]}
    />
  )
}

export function CabinetsPage() {
  return (
    <SimpleDirectory
      title="Кабинеты"
      subtitle="Номера кабинетов и их расположение (этаж/корпус)."
      endpoint="/api/directories/cabinets"
      fields={[
        { name: 'cabinet_number', label: 'Номер кабинета', required: true, maxLength: 20 },
        { name: 'location', label: 'Расположение (этаж/корпус)', maxLength: 100 },
      ]}
      columns={[
        { label: 'Номер кабинета', render: (item) => item.cabinet_number },
        { label: 'Расположение', render: (item) => item.location || '—' },
      ]}
    />
  )
}

export function ExamTypesPage() {
  return (
    <SimpleDirectory
      title="Виды осмотров"
      subtitle="Диспансеризация, профилактический осмотр и периодичность в месяцах."
      endpoint="/api/directories/exam-types"
      fields={[
        { name: 'name', label: 'Наименование', required: true, maxLength: 100 },
        {
          name: 'periodicity_months',
          label: 'Периодичность, месяцев',
          type: 'number',
          required: true,
          min: 1,
          max: 32767,
        },
      ]}
      columns={[
        { label: 'Наименование', render: (item) => item.name },
        {
          label: 'Периодичность',
          render: (item) => `${item.periodicity_months} мес.`,
        },
      ]}
    />
  )
}

export function MedicalServicesPage() {
  const [serviceTypes, setServiceTypes] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    api
      .get('/api/directories/service-types')
      .then((data) => {
        if (!cancelled) setServiceTypes(data)
      })
      .catch((err) => {
        if (!cancelled) setError(err.message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  if (loading) return <Loading />
  if (error) return <Alert>{error}</Alert>

  return (
    <SimpleDirectory
      title="Медицинские услуги"
      subtitle="Анализы и процедуры: код, наименование, тип и срок выполнения."
      endpoint="/api/directories/medical-services"
      fields={[
        { name: 'service_code', label: 'Код услуги', required: true, maxLength: 30 },
        { name: 'name', label: 'Наименование', maxLength: 150 },
        {
          name: 'service_type_id',
          label: 'Тип услуги',
          type: 'select',
          valueType: 'number',
          required: true,
          options: serviceTypes.map((type) => ({ value: type.id, label: type.name })),
        },
        {
          name: 'execution_days',
          label: 'Срок выполнения, дней',
          type: 'number',
          required: true,
          min: 1,
          max: 32767,
        },
      ]}
      columns={[
        { label: 'Код', render: (item) => item.service_code },
        { label: 'Наименование', render: (item) => item.name || '—' },
        { label: 'Тип услуги', render: (item) => item.service_type.name },
        { label: 'Срок, дней', render: (item) => item.execution_days },
      ]}
    />
  )
}
