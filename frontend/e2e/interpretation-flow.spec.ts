import { expect, test, type Page } from '@playwright/test'
import { confirmed } from './flow-helpers'

test.skip(process.env.MAINTENANCE_INTERPRETATION_E2E !== '1', 'Requires the dedicated synthetic inference server; never launches a model.')
const path = '/api/interpretation-v1/session-operations'
const source = '  🙂 가상 기록: 해수 스트레이너 차압은 모릅니다. 경보는 확인할 수 없습니다.  '
async function start(page: Page, flow = '상황 정리') {
  await page.goto('/legacy.html'); await page.getByRole('button', { name: new RegExp(`${flow} 시작`) }).click()
  await page.getByRole('button', { name: '해석 초안 사용', exact: true }).click()
}
async function generate(page: Page, raw = source) {
  await page.getByLabel('해석할 원문', { exact: true }).fill(raw)
  await page.getByLabel('해석 현장 안전 확인', { exact: true }).selectOption('clear')
  await page.getByLabel('해석 즉각 위험 우려', { exact: true }).selectOption('no')
  await page.getByRole('button', { name: '원문 해석 요청', exact: true }).click()
}
async function intake(page: Page) {
  await page.getByLabel('관찰자 역할', { exact: true }).selectOption('초급 기관사')
  await page.getByLabel('장비 표현', { exact: true }).fill('해수 냉각 스트레이너')
  await page.getByLabel('장비 운전 상태', { exact: true }).selectOption('running')
  await page.getByLabel('관찰 시각 정확도', { exact: true }).selectOption('unknown')
  await page.getByLabel('현장 안전 확인', { exact: true }).selectOption('clear')
  await page.getByLabel('즉각 위험 우려', { exact: true }).selectOption('no')
}
async function chooseCandidates(page: Page, mode: 'search' | 'unknown' = 'unknown') {
  const select = page.getByLabel(/^후보 \d+ 검토$/)
  await expect(select.first()).toBeVisible()
  for (let i = 0; i < await select.count(); i++) {
    const hasAccept = await select.nth(i).locator('option[value="accept"]').count()
    await select.nth(i).selectOption(hasAccept ? 'accept' : mode === 'search' ? 'edit' : 'omit')
  }
}
async function searchSafety(page: Page) {
  await page.getByLabel('해석 찾을 정보 종류', { exact: true }).selectOption('fault_knowledge')
  await page.getByLabel('해석 현장 안전 확인', { exact: true }).selectOption('clear')
  await page.getByLabel('해석 즉각 위험 우려', { exact: true }).selectOption('no')
}
async function read(page: Page, sessionId: string) {
  return page.evaluate(async id => {
    const result = await fetch('/api/v1/session-operations', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
      contract_version: 'v1', operation: 'sync_session_state', request_id: crypto.randomUUID(), session_id: id, client_screen: 'SC-02', payload: {},
    }) })
    return (await result.json()).data.snapshot
  }, sessionId)
}
test('첫 접수: 원문 근거·미반영·명시 확인 적용과 비보관', async ({ page }) => {
  const started = page.waitForResponse(r => r.url().endsWith('/api/v1/sessions/start'))
  await start(page); const session = (await (await started).json()).session.session_id
  await generate(page)
  await expect(page.getByText(/업무 미반영 · 후보 2개/)).toBeVisible()
  expect((await read(page, session)).intake).toBeNull()
  const select = page.getByLabel(/^후보 \d+ 검토$/)
  await expect(select.nth(0)).toHaveValue(''); await expect(select.nth(1)).toHaveValue('')
  await page.getByText('원문에서 근거 위치 확인').first().click()
  expect(await page.locator('mark').first().textContent()).toContain('🙂')
  await intake(page)
  await page.getByRole('button', { name: '확인한 내용으로 상황 적용' }).click()
  await expect(page.getByText(/모든 후보에서 채택/)).toBeVisible()
  await chooseCandidates(page)
  await page.screenshot({ path: 'test-results/phase84-ui-review.png', fullPage: true })
  await page.getByRole('button', { name: '확인한 내용으로 상황 적용' }).click()
  await expect(page.getByRole('heading', { name: '추가 정보 확인' })).toBeVisible()
  const snapshot = await read(page, session)
  expect(snapshot.intake.original_narrative).toBe(source)
  expect(snapshot.observations.find((o: { field_key: string }) => o.field_key === 'measurement_context').quality_state).toBe('unknown')
  const alarm = snapshot.observations.find((o: { field_key: string }) => o.field_key === 'alarm_state')
  const resolution = await page.evaluate(async ({ endpoint, id }) => (await (await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ contract_version: 'interpretation-v1', operation: 'get_interpretation', session_id: id, request_id: crypto.randomUUID(), client_screen: 'SC-03', expected_generation: 0 }) })).json()).resolution_refs, { endpoint: path, id: session })
  expect(resolution[alarm.observation_id]).toBe('unavailable')
  const states = page.getByLabel(/답변 상태$/)
  for (let i = 0; i < await states.count(); i++) await states.nth(i).selectOption('unknown')
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await page.getByRole('button', { name: '요약 준비', exact: true }).click()
  await expect(page.getByText('현재 확인 불가', { exact: true })).toBeVisible()
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
  await expect(page.getByText('서버 세션을 종료했습니다. 이전 입력은 복원되지 않습니다.')).toBeVisible()
})
test('수치 후보: 맥락·품질 직접 보완과 사용자 수정 출처', async ({ page }) => {
  const started = page.waitForResponse(r => r.url().endsWith('/api/v1/sessions/start'))
  await start(page); const session = (await (await started).json()).session.session_id
  await generate(page, '가상 기록: 해수 스트레이너 차압 0.4 bar를 직접 관찰했습니다.')
  await expect(page.getByLabel('후보 1 검토')).toBeVisible()
  expect(await page.getByLabel('후보 1 검토').locator('option[value="accept"]').count()).toBe(0)
  await intake(page); await page.getByLabel('후보 1 검토').selectOption('edit')
  await page.getByRole('button', { name: '확인한 내용으로 상황 적용' }).click()
  await expect(page.getByText(/정보 구분: 입력하거나 상태를 선택/)).toBeVisible()
  await page.getByLabel('후보 1 계측값·단위·계측 위치 정보 구분', { exact: true }).selectOption('received')
  await page.getByLabel('후보 1 계측값·단위·계측 위치 계측 위치', { exact: true }).fill('스트레이너 전후')
  await page.getByLabel('후보 1 계측값·단위·계측 위치 계측 시각 정확도', { exact: true }).selectOption('approximate')
  await page.getByLabel('후보 1 계측값·단위·계측 위치 계측 시각', { exact: true }).fill('가상 오전 당직 중')
  const applied = page.waitForResponse(r => r.url().endsWith(path) && r.request().postDataJSON().operation === 'apply_interpretation')
  await page.getByRole('button', { name: '확인한 내용으로 상황 적용' }).click()
  const result = await (await applied).json()
  expect(Object.values(result.review_origins)).toEqual(['user_edit'])
  await expect(page.getByRole('heading', { name: '추가 정보 확인' })).toBeVisible()
  const snapshot = await read(page, session)
  expect(snapshot.observations.find((o: { field_key: string }) => o.field_key === 'measurement_context').quality_state).toBe('received')
})
test('직접 검색: 원문 검색어와 직접 범주·안전 확인', async ({ page }) => {
  await start(page, '지식 찾기'); await generate(page, '  가상 질문: 해수 스트레이너 차압 자료  ')
  await expect(page.getByText(/업무 미반영/)).toBeVisible()
  await chooseCandidates(page, 'search'); await searchSafety(page)
  await page.getByRole('button', { name: '확인한 조건으로 가상 자료 검색' }).click()
  await expect(page.getByRole('heading', { name: '검색 결과' })).toBeVisible()
  await expect(page.getByText('가상 검증자료 1건', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '보고 초안 생성' })).toHaveCount(0)
})
test('확정 요약 검색: 현재 요약 version·사용자 선택 맥락 유지', async ({ page }) => {
  await confirmed(page)
  await page.getByRole('button', { name: '상황 기반 지식 검색', exact: true }).click()
  await page.getByRole('button', { name: '해석 초안 사용', exact: true }).click()
  await generate(page, '가상 질문: 해수 스트레이너 차압 자료')
  await chooseCandidates(page, 'search'); await searchSafety(page)
  await page.getByText('현재 요약에서 검색 맥락 선택', { exact: true }).click()
  await page.getByLabel(/변화 양상 · 추정/).check()
  const applied = page.waitForResponse(r => r.url().endsWith(path) && r.request().postDataJSON().operation === 'apply_interpretation')
  await page.getByRole('button', { name: '확인한 조건으로 가상 자료 검색' }).click()
  const request = (await applied).request().postDataJSON()
  expect(request.expected_versions.summary_version).toBe(1)
  expect(request.confirmed_payload.context_observation_refs).toHaveLength(1)
  await expect(page.getByRole('heading', { name: '검색 결과' })).toBeVisible()
})
test('처리 중 취소는 서버 초안을 폐기하고 수동 입력을 비운다', async ({ page }) => {
  await start(page); await generate(page, '가상 기록: 해수 스트레이너 모의 대기')
  await expect(page.getByText(/로컬 해석 결과를 기다립니다/)).toBeVisible()
  const discarded = page.waitForResponse(r => r.url().endsWith(path) && r.request().postDataJSON().operation === 'discard_interpretation')
  await page.getByRole('button', { name: '해석 취소·수동 입력으로' }).click()
  expect((await (await discarded).json()).status).toBe('discarded')
  await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveValue('')
  await expect(page.getByText(/업무 미반영/)).toHaveCount(0)
})
test('원문 수정·재해석은 이전 후보·검토 상태를 폐기한다', async ({ page }) => {
  await start(page); await generate(page)
  await page.getByLabel('후보 1 검토').selectOption('accept')
  await page.getByRole('button', { name: '원문 수정·다시 해석' }).click()
  await expect(page.getByLabel('해석할 원문')).toHaveValue('')
  await expect(page.getByLabel('후보 1 검토')).toHaveCount(0)
  await generate(page, '가상 기록: 해수 스트레이너 차압은 모릅니다.')
  await expect(page.getByText(/업무 미반영 · 후보 1개/)).toBeVisible()
  await expect(page.getByLabel('후보 1 검토')).toHaveValue('')
  await expect(page.getByLabel('관찰한 내용')).not.toHaveValue(source)
})
for (const [marker, copy] of [['모의 시간 초과', '해석 시간이 초과'], ['모의 출력 오류', '해석 출력이 원문 검증']]) {
  test(`${marker}: 실패 표시·수동 복귀·원문 폐기`, async ({ page }) => {
    await start(page); await generate(page, `가상 기록: 해수 스트레이너 ${marker}`)
    await expect(page.getByText(new RegExp(copy))).toBeVisible()
    await page.getByRole('button', { name: '초안 폐기·수동 입력으로' }).click()
    await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveValue('')
    await expect(page.getByRole('button', { name: '상황 제출', exact: true })).toBeEnabled()
  })
}
test('해석 응답 유실은 모델 재호출 없이 현재 초안을 조회한다', async ({ page }) => {
  let generated = 0
  await page.route(`**${path}`, async route => {
    if (route.request().postDataJSON().operation === 'request_interpretation' && ++generated === 1) {
      await route.fetch(); await route.abort('failed')
    } else await route.continue()
  })
  await start(page); await generate(page)
  await expect(page.getByText(/해석 결과를 확인하지 못했습니다/)).toBeVisible()
  await page.getByRole('button', { name: '모델 재호출 없이 초안 확인' }).click()
  await expect(page.getByText(/업무 미반영 · 후보 2개/)).toBeVisible()
  expect(generated).toBe(1)
})
test('적용 응답 유실은 동일 확인 봉투로 복구하며 관찰을 중복 생성하지 않는다', async ({ page }) => {
  const bodies: string[] = []
  await page.route(`**${path}`, async route => {
    if (route.request().postDataJSON().operation === 'apply_interpretation') {
      bodies.push(route.request().postData()!)
      if (bodies.length === 1) { await route.fetch(); await route.abort('failed'); return }
    }
    await route.continue()
  })
  await start(page); await generate(page); await intake(page); await chooseCandidates(page)
  await page.getByRole('button', { name: '확인한 내용으로 상황 적용' }).click()
  await expect(page.getByText(/확인 적용 결과가 불명확/)).toBeVisible()
  await page.getByRole('button', { name: '같은 확인 요청으로 결과 확인' }).click()
  await expect(page.getByRole('heading', { name: '추가 정보 확인' })).toBeVisible()
  expect(bodies).toHaveLength(2); expect(bodies[0]).toBe(bodies[1])
  await expect(page.getByText(/확인 전 초안 · 업무 미반영/)).toHaveCount(0)
})
test('처리 중 세션 종료와 모의 만료는 원문·후보를 복원하지 않는다', async ({ page }) => {
  await start(page); await generate(page, '가상 기록: 해수 스트레이너 모의 대기')
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
  await expect(page.getByText('서버 세션을 종료했습니다. 이전 입력은 복원되지 않습니다.')).toBeVisible()
  await page.getByRole('button', { name: /상황 정리 시작/ }).click()
  await page.getByRole('button', { name: '해석 초안 사용' }).click()
  await generate(page, '가상 기록: 해수 스트레이너 모의 만료')
  await expect(page.getByText(/세션이 만료되었거나 사용할 수 없습니다/)).toBeVisible()
  expect(await page.getByLabel('해석할 원문').count()).toBe(0)
})
test('안전·절차 보류는 기존 서버 안내로 이동한다', async ({ page }) => {
  await start(page); await generate(page, '스트레이너를 분해하는 절차를 알려줘')
  await expect(page.getByRole('heading', { name: '서버가 작업을 보류했습니다' })).toBeVisible()
  await expect(page.getByText(/조작·정비 절차 또는 운전 판단 요청은/)).toBeVisible()
  await expect(page.getByText(/업무 미반영/)).toHaveCount(0)
})
