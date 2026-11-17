import { expect, type Locator, type Page } from '@playwright/test'

export const reviewLabel = '현재 초안의 정보 성격·미확인 사항·자료 제한을 검토했습니다.'
export const safetyNoticeText = '위험이 있을 경우 상급자에게 먼저 보고하세요'
export async function startReport(page: Page) {
  await page.getByRole('button', { name: '보고 초안 작성', exact: true }).click()
  await page.getByRole('dialog', { name: safetyNoticeText }).getByRole('button', { name: '보고 작성 계속', exact: true }).click()
}
export async function openQuestions(page: Page, group: 'required' | 'optional') {
  const summary = page.locator('summary').filter({
    hasText: group === 'required' ? '보고에 필요한 추가 질문' : '알고 있는 세부 정보 추가',
  })
  if (await summary.locator('..').getAttribute('open') === null) await summary.click()
}
const choiceQuestions = ['장비 운전 상태', '계측 기록 여부', '경보 여부', '책임자 보고 상태', '기수행 조치 여부', '조치 승인 상태']
export async function answer(form: Page | Locator, label: string, resolution: string, value?: string) {
  if (choiceQuestions.includes(label)) {
    await form.getByLabel(label, { exact: true }).selectOption(value === undefined ? resolution : 'value:' + value)
    return
  }
  await form.getByLabel(`${label} 답변 상태`, { exact: true }).selectOption(resolution)
  if (value !== undefined) await form.getByLabel(label, { exact: true }).fill(value)
}
export async function enterReportBasics(page: Page, description = '가상 보고 기록: 표시 변화') {
  await page.goto('/legacy.html?report')
  await startReport(page)
  if (process.env.MAINTENANCE_REPORT_SEARCH_E2E === '1') await page.getByRole('button', { name: '항목별로 직접 입력' }).click()
  await page.getByLabel('현장 위험 징후', { exact: true }).selectOption('clear')
  await page.getByLabel('즉각 위험 우려', { exact: true }).selectOption('no')
  await page.getByLabel('작성 역할', { exact: true }).fill('당직 기관사')
  await page.getByLabel('일반 장비 표현', { exact: true }).fill('해수 냉각 스트레이너')
  await page.getByLabel('관찰 설명 원문', { exact: true }).fill(description)
  await page.getByLabel('이 내용은 어떻게 알았나요?', { exact: true }).selectOption('estimated')
  await page.getByLabel('관찰 시각 상태·정확도', { exact: true }).selectOption('unavailable')
}
export async function reportReady(page: Page) {
  await enterReportBasics(page)
  await openQuestions(page, 'required')
  await page.getByRole('button', { name: '위 9개를 미확인으로 표시', exact: true }).click()
  await openQuestions(page, 'optional')
  await answer(page, '계측 기록 여부', 'unknown')
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await page.getByRole('button', { name: '확인하고 초안 보기', exact: true }).click()
  await expect(page.getByRole('heading', { name: '현재 보고 초안을 검토해 주세요' })).toBeVisible()
}
export async function searchReady(page: Page) {
  await reportReady(page)
  await page.getByRole('button', { name: '참고자료 찾아보기', exact: true }).click()
}
export async function source(page: Page, question = '가상 질문: 관찰·고장 관련 차압 자료') {
  await page.getByLabel('찾고 싶은 내용', { exact: true }).fill(question)
  await safety(page)
}
export async function safety(page: Page) {
  const change = page.getByRole('button', { name: '안전 답변 바꾸기' })
  if (await change.isVisible()) await change.click()
  await page.getByLabel('검색 현장 위험 징후', { exact: true }).selectOption('clear')
  await page.getByLabel('검색 즉각 위험 우려', { exact: true }).selectOption('no')
}
export async function search(page: Page, term = '차압') {
  await page.getByLabel('찾고 싶은 내용', { exact: true }).fill(term)
  if (!await page.getByText('현재 상황 기록의 안전 답변을 사용합니다.').isVisible()
      && !await page.getByText('이전 검색의 안전 답변을 사용합니다.').isVisible()) await safety(page)
  await page.getByRole('button', { name: '가상 자료 검색', exact: true }).click()
  await expect(page.getByRole('region', { name: '현재 검색 결과', exact: true })).toBeVisible()
}
export async function select(page: Page) {
  await page.getByText('자료 상세·출처와 제한 확인', { exact: true }).click()
  await page.getByLabel('적용 제한을 읽었으며 가상 검증자료임을 확인했습니다.', { exact: true }).check()
  await page.getByRole('button', { name: '보고 초안에 가상 자료 선택', exact: true }).click()
  await expect(page.getByText('현재 요약에 연결해 선택했습니다. 실제 근거는 아닙니다.', { exact: true })).toBeVisible()
}
