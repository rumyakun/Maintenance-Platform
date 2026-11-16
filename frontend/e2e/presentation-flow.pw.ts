import { expect, test, type Page } from '@playwright/test'
import { openQuestions, reviewLabel, safety, search } from './report-search-helpers'

const card = '해수 스트레이너 차압 변화 관찰 기록 예시'
const checkRecord = '기록하고 누락 항목 확인'

async function startCase(page: Page) {
  await page.goto('/')
  await expect(page.getByText('발표용 데모 · 모의 추론')).toBeVisible()
  await page.getByRole('button', { name: '가상 사례로 시작' }).click()
  await expect(page.getByLabel('관찰 설명 원문')).toHaveValue(/차압 표시가 흔들리는/)
}

test('one case shows validation, an unassisted draft, search candidate review, and final review', async ({ page, request }) => {
  expect(await (await request.get('/healthz')).json()).toMatchObject({ mode: 'presentation', llm: 'simulated' })
  expect((await request.post('/api/interpretation-v1/session-operations', { data: {} })).status()).toBe(404)
  expect((await request.get('/legacy.html')).status()).toBe(404)
  await startCase(page)
  await page.getByRole('button', { name: checkRecord }).click()
  await expect(page.getByRole('heading', { name: '확인할 항목 1개' })).toBeVisible()
  await openQuestions(page, 'required')
  await page.getByRole('button', { name: '위 1개를 미확인으로 표시' }).click()
  await page.getByRole('button', { name: '답변 반영' }).click()
  await expect(page.getByRole('heading', { name: '현재 상황 요약을 검토해 주세요' })).toBeVisible()
  await page.getByRole('button', { name: '확인하고 초안 보기' }).click()

  const overview = page.getByRole('region', { name: '보고 초안 한눈에 보기' })
  const materials = page.getByRole('region', { name: '선택한 참고자료' })
  await expect(overview).toContainText('차압계 표시가 잠시 오르내렸습니다.')
  await expect(overview).toContainText(/최근 변경·작업.*미확인/)
  await expect(page.getByRole('region', { name: '전달받은 정보', exact: true })).toContainText('해수에 부유물이 보였다고 전달받았습니다.')
  await expect(page.getByRole('region', { name: '사용자 추정', exact: true })).toContainText('해수 상태와 관련이 있을 가능성을 생각했습니다.')
  await expect(page.getByRole('region', { name: '계측 기록', exact: true })).toContainText('12 kPa')
  await expect(materials).toContainText('선택한 참고자료 없음')

  await page.getByRole('button', { name: '참고자료 찾아보기' }).click()
  await page.getByRole('button', { name: '시연 질문 넣기' }).click()
  await page.getByRole('button', { name: '검색 조건 후보 요청' }).click()
  const candidates = page.getByRole('region', { name: '검색 조건 후보 확인' })
  await expect(candidates).toContainText('모의 추론 결과')
  await expect(candidates).toContainText('원문 인용: 관찰·고장')
  await expect(candidates).toContainText('원문 인용: 차압')
  await expect(page.getByRole('region', { name: '현재 검색 결과' })).toHaveCount(0)
  await page.getByLabel('검색 후보 1 검토', { exact: true }).selectOption('accept')
  await page.getByLabel('검색 후보 2 검토', { exact: true }).selectOption('accept')
  await page.getByLabel('찾을 정보 종류').selectOption('fault_knowledge')
  await safety(page)
  await page.getByRole('button', { name: '확인한 조건으로 검색' }).click()
  await expect(page.getByRole('region', { name: '현재 검색 결과' })).toContainText(card)

  await page.getByText('자료 상세·출처와 제한 확인', { exact: true }).click()
  const select = page.getByRole('button', { name: '보고 초안에 가상 자료 선택' })
  await expect(select).toBeDisabled()
  await page.getByLabel('적용 제한을 읽었으며 가상 검증자료임을 확인했습니다.').check()
  await select.click()
  await page.getByRole('button', { name: '현재 보고로 돌아가기' }).click()
  await page.getByRole('button', { name: '선택한 자료로 초안 구성' }).click()
  await expect(materials).toContainText(card)
  await expect(materials).toContainText('실제 근거 없음')
  await page.getByLabel(reviewLabel).check()
  await page.getByRole('button', { name: '현재 초안 검토 완료' }).click()
  await expect(page.getByText('현재 초안 검토를 마쳤습니다.', { exact: false })).toBeVisible()

  await page.getByRole('button', { name: '참고자료 찾아보기' }).click()
  await search(page, '차압')
  await expect(page.getByRole('region', { name: '현재 검색 결과' })).toContainText(card)
  await page.getByRole('button', { name: '종료하고 입력 폐기' }).click()
  await expect(page.getByText('작성을 종료하고 입력을 폐기했습니다.', { exact: false })).toBeVisible()
})

test('the same case demonstrates the safe handoff when the presenter selects a risk', async ({ page }) => {
  await startCase(page)
  await page.getByLabel('현장 위험 징후', { exact: true }).selectOption('observed')
  await expect(page.getByRole('region', { name: '책임자에게 전달할 메모' })).toContainText('차압계 표시가 잠시 오르내렸습니다.')
  await page.getByRole('button', { name: checkRecord }).click()
  await expect(page.getByRole('heading', { name: '상황보고 작성을 보류합니다' })).toBeVisible()
  await expect(page.getByRole('region', { name: '책임자에게 전달할 메모' })).toBeVisible()
  await expect(page.getByRole('button', { name: '확인하고 초안 보기' })).toHaveCount(0)
  await page.getByRole('button', { name: '가상 사례 다시 불러오기' }).click()
  await expect(page.getByLabel('현장 위험 징후', { exact: true })).toHaveValue('clear')
})
