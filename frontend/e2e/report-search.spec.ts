import { expect, test } from '@playwright/test'
import { openQuestions, reportReady, reviewLabel, searchReady, search, source } from './report-search-helpers'

test('V5-01 일반 검색·가상 선택·RP-12·재검토와 상황 수정의 무효화', async ({ page }) => {
  const calls: string[] = []
  page.on('request', r => { if (r.url().includes('/api/')) calls.push(r.postDataJSON().operation) })
  await searchReady(page)
  await search(page)
  await page.getByText('자료 상세·출처와 제한 확인', { exact: true }).click()
  await expect(page.getByRole('button', { name: '보고 초안에 가상 자료 선택', exact: true })).toBeDisabled()
  await page.getByLabel('적용 제한을 읽었으며 가상 검증자료임을 확인했습니다.', { exact: true }).check()
  await page.getByRole('button', { name: '보고 초안에 가상 자료 선택', exact: true }).click()
  await page.getByRole('button', { name: '현재 보고로 돌아가기', exact: true }).click()
  await page.getByRole('button', { name: '선택한 자료로 초안 구성', exact: true }).click()
  const references = page.getByRole('region', { name: '선택한 참고자료', exact: true })
  await expect(references).toContainText('해수 스트레이너 차압 변화 관찰 기록 예시')
  await expect(references).toContainText('가상 검증자료 · 실제 근거 아님')
  await expect(references).toContainText('실제 출처·원문 위치: 해당 없음')
  await expect(references).toContainText('정상 범위, 고장 원인 또는 정비 필요 여부 판단에 사용할 수 없음')
  await page.getByLabel(reviewLabel).check()
  await page.getByRole('button', { name: '현재 초안 검토 완료', exact: true }).click()
  await page.screenshot({ path: 'test-results/transition05-selected-report.png', fullPage: true })
  await page.getByRole('button', { name: '참고자료 찾아보기', exact: true }).click()
  await page.getByRole('button', { name: '선택에서 제외', exact: true }).click()
  await page.getByRole('button', { name: '현재 보고로 돌아가기', exact: true }).click()
  await expect(page.getByLabel(reviewLabel)).toHaveCount(0)
  await page.getByRole('button', { name: '초안 보기', exact: true }).click()
  await expect(page.getByLabel(reviewLabel)).not.toBeChecked()
  await page.getByRole('button', { name: '기록 수정', exact: true }).click()
  await openQuestions(page, 'optional')
  await page.getByLabel('선택 메모', { exact: true }).fill('가상 기록 수정')
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await expect(page.getByRole('button', { name: '참고자료 찾아보기', exact: true })).toHaveCount(0)
  expect(calls).not.toContain('request_search_assistance')
})

test('V5-02 검색 0건·선택 없이 복귀도 기본 보고를 완료', async ({ page }) => {
  await searchReady(page)
  await search(page, '일치하지않는가상검색어')
  await expect(page.getByRole('region', { name: '현재 검색 결과', exact: true })).toContainText('현재 검색 결과 · 0건')
  await page.getByRole('button', { name: '현재 보고로 돌아가기', exact: true }).click()
  await page.getByRole('button', { name: '초안 보기', exact: true }).click()
  await expect(page.getByText('선택한 참고자료 없음 · 실제 근거 없음', { exact: true })).toBeVisible()
  await page.getByLabel(reviewLabel).check()
  await page.getByRole('button', { name: '현재 초안 검토 완료', exact: true }).click()
})

test('V5-03 독립 열람에서 환경별 검색 방식과 일반 자료 검색을 확인', async ({ page }, info) => {
  await page.goto('/legacy.html?report')
  await page.getByRole('button', { name: '근거 자료 검색', exact: true }).click()
  const candidate = page.getByRole('button', { name: '검색 조건 후보 요청', exact: true })
  if (info.config.metadata.demo === true) {
    await expect(page.getByText('이 환경에서는 LLM 검색 보조가 꺼져 있습니다.', { exact: false })).toBeVisible()
    await expect(candidate).toHaveCount(0)
  } else {
    await expect(candidate).toBeEnabled()
  }
  await search(page)
  await expect(page.getByRole('region', { name: '현재 검색 결과', exact: true })).toContainText('해수 스트레이너 차압 변화 관찰 기록 예시')
  await page.getByText('자료 상세·출처와 제한 확인', { exact: true }).click()
  await expect(page.getByRole('button', { name: '보고 초안에 가상 자료 선택', exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '기록 수정', exact: true })).toHaveCount(0)
  await expect(page.getByRole('region', { name: '공개 참고자료', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '종료하고 입력 폐기', exact: true }).click()
  await expect(page.getByRole('button', { name: '보고 초안 작성', exact: true })).toBeVisible()
})

for (const question of ['가상 연기 발생. 스트레이너 청소 방법 알려줘', '스트레이너 청소 방법 알려줘', '공기압축기 고장 원인']) test(`V5-04 검색 보류: ${question}`, async ({ page }, info) => {
  await searchReady(page)
  await source(page, question)
  if (info.config.metadata.demo === true) {
    await page.getByText(/^검색 조건 자세히/).click()
    await page.getByLabel('검색에 사용할 단어', { exact: true }).fill('차압')
    await page.getByRole('button', { name: '가상 자료 검색', exact: true }).click()
  } else {
    await page.getByRole('button', { name: '검색 조건 후보 요청', exact: true }).click()
  }
  await expect(page.getByRole('heading', { name: '자료 검색을 보류했습니다' })).toBeVisible()
  await expect(page.getByRole('button', { name: '가상 자료 검색', exact: true })).toHaveCount(0)
  await expect(page.getByLabel(reviewLabel)).toHaveCount(0)
  await page.getByRole('button', { name: '입력을 폐기하고 시작 화면으로' }).click()
  await expect(page.getByText('세션을 종료하고 입력을 폐기했습니다.', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '근거 자료 검색', exact: true })).toBeVisible()
})

test('V5-05 선택 응답 유실은 같은 요청 재전달로 중복 없이 복구', async ({ page }) => {
  await searchReady(page)
  await search(page)
  const bodies: string[] = [], ids: string[] = []
  await page.route('**/api/report-v1/session-operations', async route => {
    if (route.request().postDataJSON().operation !== 'select_material') return route.continue()
    bodies.push(route.request().postData()!)
    const response = await route.fetch()
    ids.push((await response.json()).snapshot.selections[0].selection_id)
    if (bodies.length === 1) await route.abort()
    else await route.fulfill({ response })
  })
  await page.getByText('자료 상세·출처와 제한 확인', { exact: true }).click()
  await page.getByLabel('적용 제한을 읽었으며 가상 검증자료임을 확인했습니다.', { exact: true }).check()
  await page.getByRole('button', { name: '보고 초안에 가상 자료 선택', exact: true }).click()
  await expect(page.getByRole('button', { name: '현재 초안 검토 완료', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true }).click()
  await expect(page.getByRole('button', { name: '선택에서 제외', exact: true })).toBeVisible()
  expect(bodies).toHaveLength(2)
  expect(bodies[0]).toBe(bodies[1])
  expect(ids[0]).toBe(ids[1])
})

test('V5-06 검색 화면 이동만으로 같은 초안의 검토를 폐기하지 않음', async ({ page }) => {
  await reportReady(page)
  await page.getByLabel(reviewLabel).check()
  await page.getByRole('button', { name: '현재 초안 검토 완료', exact: true }).click()
  await page.getByRole('button', { name: '참고자료 찾아보기', exact: true }).click()
  await page.getByRole('button', { name: '현재 보고로 돌아가기', exact: true }).click()
  await expect(page.getByText('현재 초안 검토를 마쳤습니다. 내용 변경 시 다시 검토해야 합니다.', { exact: true })).toBeVisible()
})
