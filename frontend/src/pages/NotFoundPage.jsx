import { Link } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <div className="not-found">
      <h1>Страница не найдена</h1>
      <p className="muted">Проверьте адрес или вернитесь на главную страницу.</p>
      <Link to="/" className="btn btn-primary">
        На главную
      </Link>
    </div>
  )
}
