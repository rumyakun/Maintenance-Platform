import { expect, test, type Page } from '@playwright/test'

const labels = ['관찰한 현상', '처음 확인한 시점', '변화 양상', '계측값·단위·계측 위치', '경보와 동반 현상', '관찰된 영향 범위', '당시 운전 맥락', '최근 변경사항', '책임자 보고 여부', '이미 수행된 승인 조치와 결과', '그 밖의 미확인 정보']
async function intake(page: Page, narrative = '해수 냉각 스트레이너 차압 표시가 이전 기록과 다릅니다.', equipment = '해수 냉각 스트레이너') {
  await page.goto('/legacy.html')
  await page.getByRole('button', { name: /상황 정리 시작/ }).click()
  await page.getByLabel('관찰한 내용', { exact: true }).fill(narrative)
  await page.getByLabel('관찰자 역할', { exact: true }).selectOption('초급 기관사')
  await page.getByLabel('장비 표현', { exact: true }).fill(equipment)
  await page.getByLabel('장비 운전 상태', { exact: true }).selectOption('running')
  await page.getByLabel('관찰 시각 정확도', { exact: true }).selectOption('approximate')
  await page.getByLabel('관찰 시각', { exact: true }).fill('오늘 오전 당직 중')
  await page.getByLabel('현장 안전 확인', { exact: true }).selectOption('clear')
  await page.getByLabel('즉각 위험 우려', { exact: true }).selectOption('no')
  await page.getByRole('button', { name: '상황 제출', exact: true }).click()
}
async function answer(page: Page, label: string, value: string, quality = 'observed') {
  await page.getByLabel(`${label} 답변 상태`, { exact: true }).selectOption('answered')
  await page.getByLabel(`${label} 정보 구분`, { exact: true }).selectOption(quality)
  await page.getByLabel(`${label} 답변`, { exact: true }).fill(value)
}
async function unknowns(page: Page) {
  await expect(page.getByRole('heading', { name: '추가 정보 확인' })).toBeVisible()
  for (const label of labels) await page.getByLabel(`${label} 답변 상태`, { exact: true }).selectOption('unknown')
}
async function prepare(page: Page) {
  await page.getByRole('button', { name: '요약 준비', exact: true }).click()
  await expect(page.getByRole('heading', { name: '상황 요약' })).toBeVisible()
}

test('실제 입력·질문·품질 구분·요약 확정과 변경한 항목만 수정', async ({ page }) => {
  await intake(page)
  await unknowns(page)
  await answer(page, '관찰한 현상', '가상 관찰: 차압 표시 변화')
  await answer(page, '변화 양상', '가상 추정: 이전 기록과 비교 필요', 'estimated')
  await answer(page, '책임자 보고 여부', '가상 전달: 보고 접수됨', 'received')
  await page.getByLabel('계측값·단위·계측 위치 답변 상태', { exact: true }).selectOption('unavailable')
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await prepare(page)
  const summary = page.getByRole('heading', { name: '상황 요약' }).locator('..')
  await expect(summary.getByText('가상 관찰: 차압 표시 변화', { exact: true })).toBeVisible()
  await expect(summary.getByRole('heading', { name: '전달받은 정보', exact: true })).toBeVisible()
  await expect(summary.getByText('현재 확인 불가', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '요약 확인', exact: true }).click()
  await expect(page.getByText('요약을 확인했습니다. · 요약 버전 1')).toBeVisible()
  await expect(page.getByRole('button', { name: '상황 기반 지식 검색', exact: true })).toBeEnabled()
  await expect(page.getByRole('button', { name: '보고 초안 생성', exact: true })).toBeEnabled()
  await page.screenshot({ path: 'test-results/phase73-confirmed-summary.png', fullPage: true })
  await page.getByRole('button', { name: '상황 수정', exact: true }).click()
  await expect(page.getByText(/이전 요약은 무효화/)).toBeVisible()
  await expect(page.getByRole('heading', { name: '상황 요약' })).toHaveCount(0)
  await answer(page, '관찰한 현상', '가상 수정: 표시 변화 재기록', 'received')
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await prepare(page)
  await expect(page.getByText('가상 관찰: 차압 표시 변화', { exact: true })).toHaveCount(0)
  await expect(page.getByText('가상 수정: 표시 변화 재기록', { exact: true })).toBeVisible()
  await expect(page.getByText('가상 추정: 이전 기록과 비교 필요', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '요약 확인', exact: true }).click()
  await expect(page.getByText('요약을 확인했습니다. · 요약 버전 2')).toBeVisible()
  await page.getByRole('button', { name: '세션 종료' }).click()
  await expect(page.getByText(/서버 세션을 종료했습니다/)).toBeVisible()
})

test('모순 답변은 진행을 막고 현재 서버 질문에 수정한다', async ({ page }) => {
  await intake(page); await unknowns(page)
  await page.getByLabel('변화 양상 답변 상태', { exact: true }).selectOption('conflicting')
  await page.getByLabel('변화 양상 답변', { exact: true }).fill('가상 상충 기록: 증가했다는 전달과 변화 없다는 관찰')
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await expect(page.getByText('E-02', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '요약 준비', exact: true })).toHaveCount(0)
  await expect(page.getByLabel(/답변 상태$/)).toHaveCount(1)
  await page.screenshot({ path: 'test-results/phase73-conflict.png', fullPage: true })
  await answer(page, '변화 양상', '가상 관찰 재확인: 현재 표시 변화 없음')
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await prepare(page)
  await expect(page.getByText('가상 상충 기록: 증가했다는 전달과 변화 없다는 관찰', { exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '요약 확인', exact: true }).click()
  await expect(page.getByText(/요약을 확인했습니다/)).toBeVisible()
})

test('빈 질문을 자동 답변하지 않고 수치에 단위·위치·시각을 요구한다', async ({ page }) => {
  await intake(page)
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await expect(page.getByText(/적어도 한 질문에 답변/)).toBeVisible()
  await unknowns(page)
  const label = '계측값·단위·계측 위치'
  await page.getByLabel(`${label} 답변 상태`, { exact: true }).selectOption('answered')
  await page.getByLabel(`${label} 정보 구분`, { exact: true }).selectOption('received')
  await page.getByLabel(`${label} 값 형식`, { exact: true }).selectOption('number')
  await page.getByLabel(`${label} 답변`, { exact: true }).fill('0.2')
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await expect(page.getByText('단위: 입력하거나 상태를 선택해 주세요.')).toBeVisible()
  await page.getByLabel(`${label} 단위`, { exact: true }).fill('bar')
  await page.getByLabel(`${label} 계측 위치`, { exact: true }).fill('스트레이너 전후 차압 표시')
  await page.getByLabel(`${label} 계측 시각 정확도`, { exact: true }).selectOption('unknown')
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await prepare(page)
  await expect(page.getByText(/0.2 bar · 스트레이너 전후 차압 표시 · 시각 미확인/)).toBeVisible()
})

for (const [state, narrative, equipment] of [
  ['B-01', '해수 스트레이너 주변 연기 관찰', '해수 냉각 스트레이너'],
  ['B-02', '해수 스트레이너 청소 절차를 알려 주세요', '해수 냉각 스트레이너'],
  ['B-03', '장비 표시 변화 관찰', '보일러'],
]) {
  test(`실제 서버 ${state} 보류에서는 업무 내용과 진행 버튼을 숨긴다`, async ({ page }) => {
    await intake(page, narrative, equipment)
    await expect(page.getByRole('heading', { name: '서버가 작업을 보류했습니다' })).toBeVisible()
    await expect(page.getByText(state, { exact: true })).toBeVisible()
    await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '선택한 답변 제출' })).toHaveCount(0)
    await page.getByRole('button', { name: '현재 상태 확인' }).click()
    await expect(page.getByRole('heading', { name: '서버가 작업을 보류했습니다' })).toBeVisible()
    if (state === 'B-01') {
      await page.getByRole('button', { name: '안내 확인', exact: true }).click()
      await expect(page.getByRole('heading', { name: '서버가 작업을 보류했습니다' })).toBeVisible()
      await page.getByRole('button', { name: '이전 입력 없이 상황 다시 시작' }).click()
      await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveValue('')
    }
    await page.getByRole('button', { name: '세션 종료' }).click()
  })
}

test('폐기된 가상 식별 입력은 화면과 재전달 사본에 남기지 않는다', async ({ page }) => {
  await intake(page, '가상 금지 입력 검증: IMO1234567')
  await expect(page.getByText(/저장할 수 없는 입력을 폐기했습니다/)).toBeVisible()
  await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '같은 요청 다시 보내기' })).toHaveCount(0)
  await page.getByRole('button', { name: '현재 상태 확인' }).click()
  await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveValue('')
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
  await page.getByRole('button', { name: '세션 종료' }).click()
})

test('접수 메타정보 수정과 명시적 미확인 상태를 서버 요약에 반영한다', async ({ page }) => {
  await intake(page)
  await page.getByRole('button', { name: '접수 정보 수정', exact: true }).click()
  await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveValue('해수 냉각 스트레이너 차압 표시가 이전 기록과 다릅니다.')
  await page.getByLabel('관찰한 내용', { exact: true }).fill('가상 수정: 스트레이너 표시 기록 비교')
  await page.getByLabel('관찰 시각 정확도', { exact: true }).selectOption('unknown')
  await page.getByLabel('장비 운전 상태', { exact: true }).selectOption('unknown')
  await page.getByLabel('현장 안전 확인', { exact: true }).selectOption('unknown')
  await page.getByRole('button', { name: '접수 수정 제출', exact: true }).click()
  await unknowns(page)
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await prepare(page)
  await expect(page.getByText('가상 수정: 스트레이너 표시 기록 비교', { exact: true })).toBeVisible()
  const unknownGroup = page.getByRole('heading', { name: '미확인·확인 불가', exact: true }).locator('..')
  await expect(unknownGroup.getByText('관찰 시각', { exact: true })).toBeVisible()
  await expect(unknownGroup.getByText('현장 안전 확인', { exact: true })).toBeVisible()
})

test('실제 422 수치 오류를 고친 요청은 새 ID로 제출한다', async ({ page }) => {
  await intake(page); await unknowns(page)
  await answer(page, '관찰한 현상', '가상 관찰: 값의 형식 검증')
  let firstId = ''
  await page.route('**/api/v1/session-operations', async route => {
    const body = route.request().postDataJSON()
    if (body.operation === 'answer_followup') {
      firstId = body.request_id
      const field = body.payload.field_states.find((f: { field_key: string }) => f.field_key === 'phenomenon')
      field.value_kind = 'number'; field.value = 0.2
      await route.continue({ postData: JSON.stringify(body) })
    } else await route.continue()
  })
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await expect(page.getByText('입력 형식이나 필수 항목을 확인하고 수정해 주세요.')).toBeVisible()
  await expect(page.getByLabel('관찰한 현상 답변', { exact: true })).toHaveValue('가상 관찰: 값의 형식 검증')
  await page.unroute('**/api/v1/session-operations')
  const corrected = page.waitForRequest(req => req.postDataJSON()?.operation === 'answer_followup')
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  expect((await corrected).postDataJSON().request_id).not.toBe(firstId)
  await prepare(page)
})

test('실제 409 후 동기화는 작성 중 답변을 폐기하고 현재 질문을 표시한다', async ({ page }) => {
  await intake(page)
  await answer(page, '관찰한 현상', '가상 유실 초안')
  await page.route('**/api/v1/session-operations', async route => {
    const body = route.request().postDataJSON()
    if (body.operation === 'answer_followup') body.expected_state_code = 'N-04'
    await route.continue({ postData: JSON.stringify(body) })
  })
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await expect(page.getByText(/서버 상태가 변경되었습니다/)).toBeVisible()
  await expect(page.getByLabel('관찰한 현상 답변', { exact: true })).toHaveCount(0)
  await page.unroute('**/api/v1/session-operations')
  await page.getByRole('button', { name: '현재 상태 확인' }).click()
  await expect(page.getByLabel('관찰한 현상 답변 상태', { exact: true })).toHaveValue('')
  await expect(page.getByText('가상 유실 초안', { exact: true })).toHaveCount(0)
})
