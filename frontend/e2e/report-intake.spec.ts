import { expect, test, type Page } from '@playwright/test'
import { startReport } from './report-search-helpers'

test.skip(process.env.MAINTENANCE_REPORT_SEARCH_E2E !== '1', 'Dedicated synthetic adapter server only')

const example = '약 20분 전 차압 표시계가 흔들리는 사항 발견'
const observation = '해수 스트레이너 차압 변화 관찰 기록 예시'
const reporting = '스트레이너 관련 보고 항목 구성 예시'

async function intake(page: Page, source: string) {
  await page.goto('/legacy.html?report')
  await startReport(page)
  await page.getByLabel('관찰한 상황', { exact: true }).fill(source)
}

test('한 번의 추가 입력 뒤 채택한 자료만 보고 초안에 표시', async ({ page }) => {
  const operations: string[] = []
  page.on('request', request => { if (request.url().includes('/api/')) operations.push(request.postDataJSON().operation) })
  await intake(page, example)
  await page.getByRole('button', { name: 'AI로 상황 검토' }).click()
  await expect(page.getByRole('heading', { name: '추가로 필요한 정보를 한 번에 확인해 주세요' })).toBeFocused()
  await expect(page.getByLabel('관찰 설명 원문', { exact: true })).toHaveValue(example)
  await expect(page.getByLabel('관찰 시각', { exact: true })).toHaveValue('약 20분 전')
  await expect(page.getByLabel('관찰 현상', { exact: true })).toHaveValue('차압 표시계가 흔들리는 사항 발견')
  await page.getByLabel('현장 위험 징후', { exact: true }).selectOption('clear')
  await page.getByLabel('즉각 위험 우려', { exact: true }).selectOption('no')
  await page.getByLabel('작성 역할', { exact: true }).fill('당직 기관사')
  await page.getByLabel('이 내용은 어떻게 알았나요?', { exact: true }).selectOption('observed')
  await page.getByLabel('관찰 현상 정보 성격', { exact: true }).selectOption('observed')
  await page.getByRole('button', { name: '위 8개를 미확인으로 표시' }).click()
  await page.getByRole('button', { name: '확인하고 근거 후보 보기' }).click()
  await expect(page.getByRole('heading', { name: 'AI가 제안한 근거 후보' })).toBeFocused()
  await expect(page.getByRole('button', { name: '초안 완성' })).toBeDisabled()
  await page.getByLabel(`${observation} 검토`, { exact: true }).selectOption('accept')
  await page.getByLabel(`${reporting} 검토`, { exact: true }).selectOption('omit')
  await page.getByRole('button', { name: '초안 완성' }).click()
  await expect(page.getByRole('heading', { name: '현재 보고 초안을 검토해 주세요' })).toBeVisible()
  const materials = page.getByRole('region', { name: '선택한 참고자료', exact: true })
  await expect(materials).toContainText(observation)
  await expect(materials).not.toContainText(reporting)
  expect(operations).toEqual(['start_session', 'analyze_report_intake', 'update_report', 'prepare_summary', 'confirm_summary', 'review_report_materials', 'build_report_draft'])
})

test('누락이 없으면 정리 내용 확인에서 후보 검토로 이동', async ({ page }) => {
  await intake(page, `${example}. 당직 기관사. 순찰 중 처음 발견. 표시가 반복해서 흔들림. 펌프 운전 중. 교대 후 작업 없음. 경보 미확인. 아직 보고하지 않음. 수행한 조치 없음.`)
  await page.getByText('안전 응답 및 정보 성격 미리 입력', { exact: true }).click()
  await page.getByLabel('현장 위험 징후', { exact: true }).selectOption('clear')
  await page.getByLabel('즉각 위험 우려', { exact: true }).selectOption('no')
  await page.getByLabel('원문 전체의 정보 성격', { exact: true }).selectOption('observed')
  await page.getByRole('button', { name: 'AI로 상황 검토' }).click()
  await expect(page.getByRole('heading', { name: 'AI가 정리한 내용을 확인해 주세요' })).toBeVisible()
  await page.getByRole('button', { name: '확인하고 근거 후보 보기' }).click()
  await expect(page.getByRole('heading', { name: 'AI가 제안한 근거 후보' })).toBeVisible()
  await page.getByLabel(`${observation} 검토`, { exact: true }).selectOption('omit')
  await page.getByLabel(`${reporting} 검토`, { exact: true }).selectOption('omit')
  await page.getByRole('button', { name: '초안 완성' }).click()
  await expect(page.getByRole('heading', { name: '현재 보고 초안을 검토해 주세요' })).toBeVisible()
  const materials = page.getByRole('region', { name: '선택한 참고자료', exact: true })
  await expect(materials).not.toContainText(observation)
  await expect(materials).not.toContainText(reporting)
})

test('모델 실패 시 원문이 있는 직접 입력으로 복귀', async ({ page }) => {
  await intake(page, `${example} 모의 미설정`)
  await page.getByRole('button', { name: 'AI로 상황 검토' }).click()
  await expect(page.getByText('AI 검토를 이용하지 못했습니다.', { exact: false })).toBeVisible()
  await expect(page.getByLabel('관찰 설명 원문', { exact: true })).toHaveValue(`${example} 모의 미설정`)
  await expect(page.getByRole('button', { name: '기록하고 누락 항목 확인' })).toBeEnabled()
})

test('위험한 기록은 후보 검토 전에 보류', async ({ page }) => {
  await intake(page, '스트레이너 근처 화재')
  await page.getByRole('button', { name: 'AI로 상황 검토' }).click()
  await expect(page.getByRole('heading', { name: '상황보고 작성을 보류합니다' })).toBeVisible()
  await expect(page.getByRole('region', { name: '책임자에게 전달할 메모' })).toContainText('스트레이너 근처 화재')
  await expect(page.getByRole('heading', { name: 'AI가 제안한 근거 후보' })).toHaveCount(0)
})
