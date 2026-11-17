import { expect, test, type Page } from '@playwright/test'
import { safetyNoticeText, startReport } from './report-search-helpers'

const observation = '약 20분 전 차압 표시계가 흔들리는 사항 발견'
const measurementCard = '해수 스트레이너 차압 변화 관찰 기록 예시'
const reportCard = '스트레이너 관련 보고 항목 구성 예시'
const syntheticModel = process.env.MAINTENANCE_REPORT_SEARCH_E2E === '1'

async function begin(page: Page, source: string) {
  await page.goto('/')
  await startReport(page)
  await expect(page.getByRole('heading', { name: '어떤 이상 현상이 있었나요?' })).toBeFocused()
  await expect(page.getByLabel('작성자 역할 (선택)')).toHaveCount(0)
  await expect(page.getByText('책임자 보고 상태', { exact: true })).toHaveCount(0)
  await expect(page.locator('main textarea, main select, main input')).toHaveCount(1)
  await page.getByLabel('이상 현상', { exact: true }).fill(source)
  await page.getByRole('button', { name: '근거 찾기', exact: true }).click()
}

test('메인 화면 동선과 모바일 검색의 단일 입력', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 710 })
  const starts: string[] = []
  page.on('request', request => { if (request.url().endsWith('/sessions/start')) starts.push(request.url()) })
  await page.goto('/')
  await expect(page.getByRole('button')).toHaveCount(2)
  const start = page.getByRole('button', { name: '보고 초안 작성', exact: true })
  await start.press('Enter')
  await expect(page.getByRole('dialog', { name: safetyNoticeText })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(start).toBeFocused()
  expect(starts).toHaveLength(0)
  await page.getByRole('button', { name: '근거 자료 검색', exact: true }).click()
  await expect(page.getByRole('heading', { name: '근거 자료 검색' })).toBeFocused()
  await expect(page.locator('main textarea, main select, main input')).toHaveCount(1)
  await page.getByRole('searchbox', { name: '검색어' }).fill('차압 표시계')
  await page.getByRole('button', { name: '검색', exact: true }).click()
  const results = page.getByRole('region', { name: '검색 결과' })
  await expect(results.getByRole('heading', { name: measurementCard })).toBeVisible()
  await expect(results.getByRole('button', { name: '제한 확인 후 채택' })).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
  await page.getByRole('button', { name: '종료하고 입력 폐기' }).click()
  await expect(start).toBeVisible()
})

test('한 번 답하면 후보가 정해지고 작성자 역할은 초안에서 입력', async ({ page }) => {
  test.skip(!syntheticModel, 'Dedicated synthetic model only')
  const operations: string[] = []
  page.on('request', request => { if (request.url().includes('/api/')) operations.push(request.postDataJSON().operation) })
  await begin(page, observation)
  await expect(page.getByRole('heading', { name: '상황을 조금 더 알려 주세요' })).toBeFocused()
  await expect(page.locator('main textarea, main select, main input')).toHaveCount(1)
  await page.getByLabel('이상을 확인했을 때 장비가 운전 중이었나요?', { exact: true }).fill('운전 중이었으며 차압 표시만 흔들렸습니다.')
  await page.getByRole('button', { name: '답변하고 근거 찾기' }).click()
  await expect(page.getByRole('heading', { name: '근거 후보' })).toBeFocused()
  await page.getByRole('article', { name: measurementCard }).getByRole('button', { name: '제한 확인 후 채택' }).click()
  await page.getByRole('article', { name: reportCard }).getByRole('button', { name: '폐기' }).click()
  await page.getByRole('button', { name: '보고 초안 만들기' }).click()
  await expect(page.getByRole('heading', { name: '보고 초안' })).toBeVisible()
  await expect(page.getByRole('region', { name: '보고 내용' })).toContainText('운전 중이었으며 차압 표시만 흔들렸습니다.')
  await expect(page.getByRole('region', { name: '채택한 참고자료' })).toContainText(measurementCard)
  await expect(page.getByRole('region', { name: '채택한 참고자료' })).not.toContainText(reportCard)
  await expect(page.getByText('책임자 보고 상태', { exact: true })).toHaveCount(0)
  await page.getByText('작성 정보 추가', { exact: true }).click()
  await page.getByLabel('작성자 역할 (선택)').fill('당직 기관사')
  await page.getByRole('button', { name: '작성자 역할 반영' }).click()
  await expect(page.getByRole('region', { name: '보고 내용' })).toContainText('당직 기관사')
  expect(operations).toEqual(['start_session', 'begin_guided_report', 'answer_guided_report', 'compose_guided_draft', 'update_guided_author'])
})

test('충분한 원문은 추가 질문 없이 후보 검토를 열고 자료 없이 초안을 만들 수 있다', async ({ page }) => {
  await begin(page, '약 20분 전 장비 운전 중 차압계 표시가 흔들렸습니다.')
  await expect(page.getByRole('heading', { name: '근거 후보' })).toBeVisible()
  await page.getByRole('article', { name: measurementCard }).getByRole('button', { name: '폐기' }).click()
  await page.getByRole('button', { name: '보고 초안 만들기' }).click()
  await expect(page.getByRole('region', { name: '채택한 참고자료' })).toContainText('채택한 자료 없음')
})

test('위험한 원문은 질문과 근거 후보보다 먼저 보류한다', async ({ page }) => {
  await begin(page, '스트레이너 근처 화재')
  await expect(page.getByRole('heading', { name: '보고 작성을 보류했습니다' })).toBeVisible()
  await expect(page.getByRole('region', { name: '책임자에게 전달할 메모' })).toContainText('스트레이너 근처 화재')
  await expect(page.getByRole('heading', { name: '근거 후보' })).toHaveCount(0)
})
