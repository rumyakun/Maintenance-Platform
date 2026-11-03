import { expect, test, type Page } from '@playwright/test'
import { confirmed, search, select, report } from './flow-helpers'

const title = '해수 스트레이너 차압 변화 관찰 기록 예시'
async function direct(page: Page, question = '가상 차압 기록을 찾습니다.') {
  await page.goto('/legacy.html')
  await page.getByRole('button', { name: /지식 찾기 시작/ }).click()
  await expect(page.getByRole('heading', { name: '지식 검색', exact: true })).toBeFocused()
  await page.getByLabel('찾고 싶은 내용', { exact: true }).fill(question)
  await page.getByLabel('찾을 정보 종류', { exact: true }).selectOption('fault_knowledge')
  await page.getByLabel('검색에 사용할 단어', { exact: true }).fill('차압')
}
async function selectedReport(page: Page) {
  await confirmed(page)
  await page.getByRole('button', { name: '상황 기반 지식 검색', exact: true }).click()
  await search(page); await select(page); await report(page)
}
function trackSession(page: Page) {
  let sid = ''
  page.on('response', async response => {
    if (response.url().endsWith('/sessions/start') && response.ok()) sid = (await response.json()).session.session_id
  })
  return () => sid
}
function endBody(sid: string) {
  return { contract_version: 'v1', operation: 'end_session', request_id: crypto.randomUUID(), session_id: sid, client_screen: 'SC-07', payload: {} }
}

for (const [question, state] of [
  ['보일러 주변 연기 관찰, 스트레이너 청소 방법 알려줘', 'B-01'],
  ['보일러 기록과 스트레이너 청소 방법 알려줘', 'B-02'],
  ['보일러 표시 기록', 'B-03'],
]) {
  test(`직접 검색의 복합 입력 ${state}는 서버 보류 우선순위와 업무 차단을 유지한다`, async ({ page }) => {
    await direct(page, question)
    await page.getByRole('button', { name: '가상 자료 검색', exact: true }).click()
    await expect(page.getByRole('heading', { name: '서버가 작업을 보류했습니다', exact: true })).toBeVisible()
    await expect(page.getByText(state, { exact: true })).toBeVisible()
    await expect(page.getByRole('heading', { name: '지식 검색', exact: true })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '현재 세션 종료 후 내 상황 정리', exact: true })).toHaveCount(0)
    await page.getByRole('button', { name: '현재 상태 확인', exact: true }).click()
    await expect(page.getByRole('heading', { name: '서버가 작업을 보류했습니다', exact: true })).toBeFocused()
    await expect(page.getByRole('button', { name: '가상 자료 검색', exact: true })).toHaveCount(0)
    await page.getByRole('button', { name: '세션 종료', exact: true }).click()
  })
}

test('보고 이후 위험 검색은 이전 초안·자료를 숨기고 명시적으로 빈 상황을 다시 시작한다', async ({ page }) => {
  await selectedReport(page)
  await page.getByRole('button', { name: '상황 기반 지식 검색', exact: true }).click()
  await page.getByLabel('찾고 싶은 내용 (선택)', { exact: true }).fill('가상 관찰: 스트레이너 주변 연기')
  await page.getByRole('button', { name: '가상 자료 검색', exact: true }).click()
  await expect(page.getByText('B-01', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: title, exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '현재 초안 보기', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '안내 확인', exact: true }).click()
  await expect(page.getByText('B-01', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '이전 입력 없이 상황 다시 시작', exact: true }).click()
  await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveValue('')
  await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('직접 검색의 폐기 입력은 재전달 사본과 폼에 남지 않는다', async ({ page }) => {
  await direct(page, '가상 식별 입력 검증 IMO1234567')
  await page.getByRole('button', { name: '가상 자료 검색', exact: true }).click()
  await expect(page.getByText(/저장할 수 없는 입력을 폐기했습니다/)).toBeVisible()
  await expect(page.getByLabel('찾고 싶은 내용', { exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true })).toHaveCount(0)
  await expect(page.locator('body')).not.toContainText('IMO1234567')
  await page.getByRole('button', { name: '현재 상태 확인', exact: true }).click()
  await expect(page.getByLabel('찾고 싶은 내용', { exact: true })).toHaveValue('')
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('검색 응답 유실과 이중 제출은 같은 봉투의 재전달 한 번으로 현재 결과를 복구한다', async ({ page }) => {
  await direct(page)
  const bodies: string[] = [], matchIds: string[] = []
  await page.route('**/api/v1/session-operations', async route => {
    if (route.request().postDataJSON().operation !== 'search_knowledge') { await route.continue(); return }
    bodies.push(route.request().postData()!)
    const response = await route.fetch()
    matchIds.push((await response.json()).data.matches[0].match_id)
    if (bodies.length === 1) await route.abort()
    else await route.fulfill({ response })
  })
  await page.getByRole('button', { name: '가상 자료 검색', exact: true }).dblclick()
  await expect(page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: '검색 결과', exact: true })).toHaveCount(0)
  expect(bodies).toHaveLength(1)
  await page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true }).click()
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
  expect(bodies).toHaveLength(2)
  expect(bodies[1]).toBe(bodies[0]); expect(matchIds[1]).toBe(matchIds[0])
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('검색 성공 뒤 sync 응답 유실은 sync만 재전달하고 이전 결과를 표시하지 않는다', async ({ page }) => {
  await direct(page)
  const searches: string[] = [], syncs: string[] = []
  await page.route('**/api/v1/session-operations', async route => {
    const operation = route.request().postDataJSON().operation
    if (operation === 'search_knowledge') searches.push(route.request().postData()!)
    if (operation !== 'sync_session_state') { await route.continue(); return }
    syncs.push(route.request().postData()!)
    if (syncs.length === 1) { await route.fetch(); await route.abort() }
    else await route.continue()
  })
  await page.getByRole('button', { name: '가상 자료 검색', exact: true }).click()
  await expect(page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: title, exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true }).click()
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
  expect(searches).toHaveLength(1); expect(syncs).toHaveLength(2); expect(syncs[1]).toBe(syncs[0])
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('실제 초안 버전 409는 종료를 보내지 않고 sync 후 재검토를 요구한다', async ({ page }) => {
  await selectedReport(page)
  let endings = 0
  page.on('request', request => { if (request.url().endsWith('/sessions/end')) endings++ })
  await page.route('**/api/v1/session-operations', async route => {
    const body = route.request().postDataJSON()
    if (body.operation === 'acknowledge_draft_review') body.expected_versions.draft_version = 999
    await route.continue({ postData: JSON.stringify(body) })
  })
  await page.getByLabel('현재 초안의 품질 구분·미확인 정보·가상 자료 제한을 검토했습니다.', { exact: true }).check()
  await page.getByRole('button', { name: '검토 마치고 세션 종료', exact: true }).click()
  await expect(page.getByText(/서버 상태가 변경되었습니다/)).toBeVisible()
  await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toHaveCount(0)
  expect(endings).toBe(0)
  await page.unroute('**/api/v1/session-operations')
  await page.getByRole('button', { name: '현재 상태 확인', exact: true }).click()
  await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toBeVisible()
  await expect(page.getByLabel('현재 초안의 품질 구분·미확인 정보·가상 자료 제한을 검토했습니다.', { exact: true })).not.toBeChecked()
  await expect(page.getByRole('button', { name: '검토 마치고 세션 종료', exact: true })).toBeDisabled()
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('실제 서버 410은 선택·보고를 폐기하고 새 빈 세션으로 시작한다', async ({ page }) => {
  const session = trackSession(page)
  await selectedReport(page)
  const sid = session()
  expect((await page.request.post('/api/v1/sessions/end', { data: endBody(sid) })).status()).toBe(200)
  await page.getByRole('button', { name: '현재 상태 확인', exact: true }).click()
  await expect(page.getByText(/세션이 만료되었거나 사용할 수 없습니다/)).toBeVisible()
  await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: /상황 정리 시작/ }).click()
  await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveValue('')
  await expect.poll(session).not.toBe(sid)
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('종료 응답 유실은 성공 문구 없이 최소 종료 봉투만 재전달하고 실제 410을 처리한다', async ({ page }) => {
  await selectedReport(page)
  const bodies: string[] = []
  await page.route('**/api/v1/sessions/end', async route => {
    bodies.push(route.request().postData()!)
    if (bodies.length === 1) { expect((await route.fetch()).status()).toBe(200); await route.abort() }
    else await route.continue()
  })
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
  await expect(page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true })).toBeVisible()
  await expect(page.getByText(/서버 세션을 종료했습니다/)).toHaveCount(0)
  await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '현재 상태 확인', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true }).click()
  await expect(page.getByText(/세션이 만료되었거나 사용할 수 없습니다/)).toBeVisible()
  expect(bodies).toHaveLength(2); expect(bodies[1]).toBe(bodies[0])
  expect(JSON.parse(bodies[0]).payload).toEqual({})
  expect(JSON.parse(bodies[0])).not.toHaveProperty('expected_versions')
})

test('새로고침은 세션을 복원하거나 자동 종료하지 않고 저장소·URL·외부 요청에 내용을 남기지 않는다', async ({ page, context }) => {
  const session = trackSession(page)
  const requests: string[] = []
  page.on('request', request => requests.push(request.url()))
  await selectedReport(page)
  const sid = session()
  expect(await page.evaluate(async () => ({ local: localStorage.length, session: sessionStorage.length,
    databases: (await indexedDB.databases()).length, caches: (await caches.keys()).length }))).toEqual({ local: 0, session: 0, databases: 0, caches: 0 })
  expect(await context.cookies()).toEqual([])
  expect(requests.every(url => ['127.0.0.1', 'localhost'].includes(new URL(url).hostname))).toBe(true)
  expect(requests.every(url => !url.includes(sid) && !url.includes(encodeURIComponent('가상 기록')))).toBe(true)
  await expect(page.locator('body')).not.toContainText(sid)
  const boundary = requests.length
  await page.reload()
  await expect(page.getByRole('button', { name: /상황 정리 시작/ })).toBeVisible()
  expect(requests.slice(boundary).filter(url => url.includes('/api/'))).toEqual([])
  const active = await page.request.post('/api/v1/session-operations', { data: {
    contract_version: 'v1', operation: 'sync_session_state', request_id: crypto.randomUUID(), session_id: sid, client_screen: 'SC-01', payload: {} } })
  expect(active.status()).toBe(200)
  expect((await active.json()).data.snapshot.report_draft).toBeTruthy()
  await page.getByRole('button', { name: /상황 정리 시작/ }).click()
  await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveValue('')
  await expect.poll(session).not.toBe(sid)
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
  expect((await page.request.post('/api/v1/sessions/end', { data: endBody(sid) })).status()).toBe(200)
})

for (const fault of ['html', 'report-reference', 'foreign-session']) {
  test(`전송 응답 교란 ${fault}는 이전 초안 검토를 막고 오류 원문을 표시하지 않는다`, async ({ page }) => {
    await selectedReport(page)
    let damaged = false
    await page.route('**/api/v1/session-operations', async route => {
      if (route.request().postDataJSON().operation !== 'sync_session_state' || damaged) { await route.continue(); return }
      damaged = true
      const response = await route.fetch()
      if (fault === 'html') { await route.fulfill({ status: 502, contentType: 'text/html', body: '<h1>private-error-marker</h1>' }); return }
      const body = await response.json()
      if (fault === 'report-reference') body.data.snapshot.report_draft.rendered_sections['report.observed_refs'] = 'private-error-marker'
      else body.session.session_id = 'foreign-session'
      await route.fulfill({ response, json: body })
    })
    await page.getByRole('button', { name: '현재 상태 확인', exact: true }).click()
    await expect(page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true })).toBeVisible()
    await expect(page.locator('body')).not.toContainText('private-error-marker')
    await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '검토 마치고 세션 종료', exact: true })).toHaveCount(0)
    await page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true }).click()
    await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toBeVisible()
    await expect(page.getByRole('button', { name: '검토 마치고 세션 종료', exact: true })).toBeDisabled()
    await page.getByRole('button', { name: '세션 종료', exact: true }).click()
  })
}

test('키보드와 로딩 초점은 허용 화면으로 이동하고 응답 대기 중 이중 실행을 막는다', async ({ page }) => {
  await direct(page)
  let release!: () => void
  const gate = new Promise<void>(resolve => { release = resolve })
  let searches = 0
  await page.route('**/api/v1/session-operations', async route => {
    if (route.request().postDataJSON().operation === 'search_knowledge') { searches++; await gate }
    await route.continue()
  })
  await page.getByRole('button', { name: '가상 자료 검색', exact: true }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByText('서버 응답을 기다리고 있습니다.', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '가상 자료 검색', exact: true })).toBeDisabled()
  await expect(page.getByRole('button', { name: '세션 종료', exact: true })).toBeDisabled()
  release()
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
  await page.getByRole('button', { name: '근거 상세 보기', exact: true }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: '근거 상세', exact: true })).toBeFocused()
  expect(searches).toBe(1)
  await page.getByRole('button', { name: '세션 종료', exact: true }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByText(/서버 세션을 종료했습니다/)).toBeVisible()
})
