export class ApiError extends Error {
  constructor(message, status = 0, errors = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.errors = errors
  }
}

function buildUrl(path, params) {
  const url = new URL(path, window.location.origin)
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value === undefined || value === null || value === '') return
      url.searchParams.set(key, String(value))
    })
  }
  return url
}

async function request(path, { method = 'GET', body, params } = {}) {
  const options = {
    method,
    credentials: 'same-origin',
    headers: {},
  }
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(body)
  }

  let response
  try {
    response = await fetch(buildUrl(path, params), options)
  } catch {
    throw new ApiError('Не удалось подключиться к серверу. Проверьте соединение и повторите попытку.')
  }

  if (!response.ok) {
    let message = 'Не удалось выполнить запрос'
    let errors = null
    const contentType = response.headers.get('content-type') || ''
    if (contentType.includes('application/json')) {
      try {
        const data = await response.json()
        if (typeof data.detail === 'string') {
          message = data.detail
        } else if (Array.isArray(data.detail) && data.detail.length > 0) {
          message = data.detail
            .map((item) => `${(item.loc || []).slice(1).join('.')}: ${item.msg}`)
            .join('; ')
        }
        errors = data.errors || null
      } catch {
        // Keep the default error message if the response is not valid JSON.
      }
    }
    if (
      response.status === 401 &&
      !path.startsWith('/api/auth/login') &&
      !path.startsWith('/api/auth/me')
    ) {
      window.dispatchEvent(new Event('auth:unauthorized'))
    }
    throw new ApiError(message, response.status, errors)
  }

  if (response.status === 204) return null
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) return response.json()
  return response
}

export const api = {
  get: (path, params) => request(path, { params }),
  post: (path, body) => request(path, { method: 'POST', body }),
  put: (path, body) => request(path, { method: 'PUT', body }),
  delete: (path) => request(path, { method: 'DELETE' }),
}

export async function downloadFile(path, filename, params) {
  const response = await request(path, { params })
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
