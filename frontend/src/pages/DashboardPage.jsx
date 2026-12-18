import { Link } from 'react-router-dom'
import { PageHeader } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { ROLE_ADMIN, ROLE_MEDWORKER, ROLE_REGISTRAR, roleLabel } from '../utils'

const ROLE_CONTENT = {
  [ROLE_ADMIN]: {
    subtitle: 'Управление пользователями, врачами и справочниками системы.',
    cards: [
      {
        to: '/admin/users',
        title: 'Пользователи',
        text: 'Создание учётных записей, смена роли, блокировка и сброс пароля.',
      },
      {
        to: '/admin/doctors',
        title: 'Врачи',
        text: 'Профили врачей: привязка пользователя, специальности и кабинета.',
      },
      {
        to: '/admin/specialties',
        title: 'Специальности',
        text: 'Ведение справочника специальностей.',
      },
      {
        to: '/admin/cabinets',
        title: 'Кабинеты',
        text: 'Ведение справочника кабинетов и их расположения.',
      },
      {
        to: '/admin/exam-types',
        title: 'Виды осмотров',
        text: 'Диспансеризация, профилактический осмотр и их периодичность.',
      },
      {
        to: '/admin/services',
        title: 'Медицинские услуги',
        text: 'Анализы и процедуры, коды, сроки выполнения.',
      },
    ],
  },
  [ROLE_REGISTRAR]: {
    subtitle: 'Регистрация пациентов, планирование осмотров и отметка неявок.',
    cards: [
      {
        to: '/patients',
        title: 'Пациенты',
        text: 'Поиск по базе и регистрация новых пациентов.',
      },
      {
        to: '/schedule',
        title: 'Расписание осмотров',
        text: 'План диспансеризации и запись на профилактический осмотр на день или период.',
      },
      {
        to: '/reports',
        title: 'Отчёты',
        text: 'Подлежащие диспансеризации, осмотры за период, назначения.',
      },
    ],
  },
  [ROLE_MEDWORKER]: {
    subtitle: 'Проведение осмотров, назначение анализов и процедур, выписки.',
    cards: [
      {
        to: '/exams',
        title: 'Мои осмотры',
        text: 'Список назначенных осмотров на день или период.',
      },
      {
        to: '/patients',
        title: 'Пациенты',
        text: 'Поиск пациентов, история осмотров и назначений, PDF-выписка.',
      },
      {
        to: '/reports',
        title: 'Отчёты',
        text: 'Списки пациентов и осмотров, назначенные анализы и процедуры.',
      },
    ],
  },
}

export default function DashboardPage() {
  const { user } = useAuth()
  const roleName = user.role.role_name
  const content = ROLE_CONTENT[roleName] || { subtitle: '', cards: [] }

  return (
    <div>
      <PageHeader
        title={`Здравствуйте, ${user.first_name}!`}
        subtitle={`${roleLabel(roleName)} · ${content.subtitle}`}
      />
      <div className="dashboard-grid">
        {content.cards.map((card) => (
          <Link key={card.to} to={card.to} className="dashboard-card">
            <h2>{card.title}</h2>
            <p>{card.text}</p>
            <span className="dashboard-card-link">Перейти</span>
          </Link>
        ))}
      </div>
      {roleName === ROLE_MEDWORKER && (
        <div className="info-panel">
          <strong>Примечание.</strong> Если при работе с пациентами система сообщает, что профиль
          врача не создан, обратитесь к администратору для привязки специальности и кабинета.
        </div>
      )}
    </div>
  )
}
