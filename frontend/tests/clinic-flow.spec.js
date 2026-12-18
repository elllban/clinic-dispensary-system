import { expect, test } from '@playwright/test'

const PASSWORD = process.env.E2E_PASSWORD || 'DemoPass123'

async function login(page, loginName) {
  await page.goto('/login')
  await page.getByLabel('Логин').fill(loginName)
  await page.getByLabel('Пароль').fill(PASSWORD)
  await page.getByRole('button', { name: 'Войти' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Здравствуйте')
}

async function logout(page) {
  const sidebarLogout = page.locator('.sidebar').getByRole('button', { name: 'Выйти' })
  await sidebarLogout.click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()
  await expect(dialog.getByText('Вы уверены, что хотите выйти?')).toBeVisible()

  await dialog.getByRole('button', { name: 'Отмена' }).click()
  await expect(dialog).toHaveCount(0)
  await expect(page).not.toHaveURL(/\/login$/)

  await sidebarLogout.click()
  await page.getByRole('dialog').getByRole('button', { name: 'Выйти' }).click()
  await expect(page).toHaveURL(/\/login$/)
}

async function expectReportPdf(page, filenamePattern) {
  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Скачать PDF' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toMatch(filenamePattern)
  expect(await download.path()).toBeTruthy()
}

async function openNav(page, name) {
  await page.locator('.nav').getByRole('link', { name, exact: true }).click()
}

async function selectByTextContains(locator, text) {
  const value = await locator.locator('option').evaluateAll(
    (options, needle) => options.find((option) => option.textContent.includes(needle))?.value,
    text,
  )
  if (!value) throw new Error(`Не найден вариант списка, содержащий «${text}»`)
  await locator.selectOption(value)
}

test('полный сценарий: регистрация пациента, осмотр, назначение и PDF', async ({ page }) => {
  const stamp = Date.now().toString()
  const surname = `Тестов${stamp.slice(-6)}`
  const fullName = `${surname} Иван Тестович`
  const oms = `E2E${stamp}`
  const conclusion = `E2E заключение ${stamp}: патологии не выявлено`

  await login(page, 'registrar')
  await openNav(page, 'Пациенты')
  await expect(page.getByRole('heading', { level: 1, name: 'Пациенты' })).toBeVisible()

  await page.getByRole('button', { name: 'Зарегистрировать пациента' }).click()
  const patientDialog = page.getByRole('dialog')
  await patientDialog.getByLabel('Фамилия').fill(surname)
  await patientDialog.getByLabel('Имя').fill('Иван')
  await patientDialog.getByLabel('Отчество').fill('Тестович')
  await patientDialog.getByLabel('Дата рождения').fill('1990-05-20')
  await patientDialog.getByLabel('Пол', { exact: true }).fill('мужской')
  await patientDialog.getByLabel('Полис ОМС').fill(oms)
  await patientDialog.getByLabel('Телефон').fill('+7-900-111-22-33')
  await patientDialog.getByLabel('Email').fill(`e2e${stamp}@example.com`)
  await patientDialog.getByRole('button', { name: 'Сохранить' }).click()
  await expect(patientDialog).toHaveCount(0)

  const filterPanel = page.locator('.filter-panel')
  await filterPanel.getByLabel('Общий поиск').fill(surname)
  await filterPanel.getByRole('button', { name: 'Найти' }).click()
  const patientLink = page.getByRole('link', { name: fullName })
  await expect(patientLink).toBeVisible()
  await patientLink.click()

  await expect(page.getByRole('heading', { level: 1, name: fullName })).toBeVisible()
  await page.getByRole('link', { name: 'Записать на осмотр' }).click()
  await expect(page).toHaveURL(/\/schedule\?patient_id=\d+/)
  await page.getByRole('button', { name: 'Записать выбранного пациента' }).click()

  const examDialog = page.getByRole('dialog')
  await expect(examDialog.getByText(fullName)).toBeVisible()
  await selectByTextContains(examDialog.getByLabel('Врач'), 'Смирнов')
  await selectByTextContains(examDialog.getByLabel('Вид осмотра'), 'Диспансеризация')
  await examDialog.getByRole('button', { name: 'Записать на осмотр' }).click()
  await expect(examDialog).toHaveCount(0)
  await expect(page.locator('.alert-success')).toContainText(fullName)
  await expect(page.locator('tbody tr', { hasText: fullName })).toBeVisible()

  await logout(page)

  await login(page, 'doctor_terapevt')
  await openNav(page, 'Мои осмотры')
  await expect(page.getByRole('heading', { level: 1, name: 'Мои осмотры' })).toBeVisible()
  const examRow = page.locator('tbody tr', { hasText: fullName }).first()
  await expect(examRow).toBeVisible()
  await examRow.getByRole('link', { name: 'Открыть' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Осмотр №')

  await page.getByLabel('Группа здоровья').fill('1')
  await page.getByLabel('Заключение').fill(conclusion)
  await page.getByLabel('Рекомендации').fill('Повторный осмотр через год')
  await page.getByRole('button', { name: 'Закрыть осмотр' }).click()
  await expect(page.locator('.alert-success')).toContainText('Осмотр закрыт')
  await expect(page.locator('.card-header .badge', { hasText: 'завершен' })).toBeVisible()
  await expect(page.getByText(conclusion, { exact: true })).toBeVisible()

  const assignmentForm = page.locator('.inline-form')
  await selectByTextContains(assignmentForm.getByLabel('Услуга'), 'LAB-001')
  await assignmentForm.getByRole('button', { name: 'Назначить' }).click()
  await expect(page.locator('.alert-success')).toContainText('Назначение добавлено')
  const assignmentRow = page.locator('tbody tr', { hasText: 'LAB-001' }).first()
  await expect(assignmentRow).toBeVisible()
  await expect(assignmentRow.getByText('назначено', { exact: true })).toBeVisible()

  await assignmentRow.getByRole('button', { name: 'Отметить выполненным' }).click()
  await expect(page.locator('.alert-success')).toContainText('Статус назначения изменён')
  await expect(
    page.locator('tbody tr', { hasText: 'LAB-001' }).first().getByText('выполнено', { exact: true }),
  ).toBeVisible()

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Скачать выписку PDF' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toMatch(/^patient_\d+_summary\.pdf$/)
  expect(await download.path()).toBeTruthy()

  await openNav(page, 'Отчёты')
  await expect(page.getByText('Подлежит осмотру в периоде или имеет просрочку:')).toBeVisible()
  await expectReportPdf(page, /^due_dispensary_report_\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}\.pdf$/)

  await page.getByRole('tab', { name: 'Осмотры за период' }).click()
  await expect(page.getByText('Всего осмотров', { exact: true })).toBeVisible()
  await expect(page.locator('tbody tr', { hasText: fullName }).first()).toBeVisible()
  await expectReportPdf(page, /^exams_report_\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}\.pdf$/)

  await page.getByRole('tab', { name: 'Назначения за период' }).click()
  await expect(page.locator('.summary-line')).toContainText('Назначений за период:')
  await expectReportPdf(
    page,
    /^assignments_report_\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}\.pdf$/,
  )
})
