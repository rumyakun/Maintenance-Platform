import { expect, test, type Locator, type Page } from '@playwright/test'
import type { ReportResponse } from '../src/report/contracts'

// Transition 4: synthetic inputs, real report API, no inference or catalog calls.
const api = '**/api/report-v1/session-operations'
const description = '가상 기록: 스트레이너 차압 표시 변화'
const reviewLabel = '현재 초안의 정보 성격·미확인 사항·자료 제한을 검토했습니다.'
const requests = new WeakMap<Page, string[]>()
test.beforeEach(({ page }) => {
  const calls: string[] = []
  requests.set(page, calls)
  page.on('request', request => { if (request.url().includes('/api/')) calls.push(request.url()) })
})
test.afterEach(({ page }) => {
  expect(requests.get(page)?.every(url => url.includes('/api/report-v1/'))).toBe(true)
})

async function answer(form: Page | Locator, label: string, resolution: string, value?: string, choice = false) {
  await form.getByLabel(`${label} 답변 상태`, { exact: true }).selectOption(resolution)
  if (value !== undefined) {
    const control = form.getByLabel(label, { exact: true })
    if (choice) await control.selectOption(value)
    else await control.fill(value)
  }
}
async function fact(form: Page | Locator, label: string, value: string, quality = 'observed') {
  await answer(form, label, 'answered', value)
  await form.getByLabel(`${label} 정보 성격`, { exact: true }).selectOption(quality)
}
async function act(page: Page, operation: string, button: string): Promise<ReportResponse> {
  const [response] = await Promise.all([
    page.waitForResponse(r => r.url().includes('/api/report-v1/') && r.request().postDataJSON().operation === operation),
    page.getByRole('button', { name: button, exact: true }).click(),
  ])
  expect(response.status()).toBe(200)
  const data = await response.json() as ReportResponse
  expect(data.outcome).toBe('completed')
  return data
}
async function entered(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: '상황보고 작성 시작', exact: true }).click()
  await page.getByLabel('현장 위험 징후', { exact: true }).selectOption('clear')
  await page.getByLabel('즉각 위험 우려', { exact: true }).selectOption('no')
  await page.getByLabel('작성 역할', { exact: true }).fill('당직 기관사')
  await page.getByLabel('일반 장비 표현', { exact: true }).fill('해수 냉각 스트레이너')
  await page.getByLabel('관찰 설명 원문', { exact: true }).fill(description)
  await page.getByLabel('설명 내용 정보 성격', { exact: true }).selectOption('estimated')
  await page.getByLabel('관찰 시각 상태·정확도', { exact: true }).selectOption('unavailable')
}
async function minimal(page: Page) {
  await entered(page)
  for (const label of ['장비 운전 상태', '관찰 현상', '처음 확인한 시점', '변화 추세', '운전 조건', '최근 변경·작업', '계측 기록 여부', '경보 여부', '책임자 보고 상태', '기수행 조치 여부']) {
    await answer(page, label, 'unknown')
  }
}
async function confirmed(page: Page) {
  await act(page, 'update_report', '기록하고 누락 항목 확인')
  await act(page, 'prepare_summary', '상황 요약 검토')
  return act(page, 'confirm_summary', '현재 요약 확인')
}
async function draft(page: Page) {
  await confirmed(page)
  return act(page, 'build_report_draft', '자료 선택 없이 초안 구성')
}
const region = (page: Page, title: string) => page.getByRole('region', { name: title, exact: true })

test('V4-01 숙련자 직접 입력: RP 12구역과 원본·숫자·전달·추정·보고/조치 맥락 보존', async ({ page }) => {
  await entered(page)
  await page.getByLabel('일반 위치 (선택)', { exact: true }).fill('기관실 공통 구역')
  await page.getByLabel('관찰 시각 상태·정확도', { exact: true }).selectOption('answered/exact')
  await page.getByLabel('관찰 시각', { exact: true }).fill('2026-11-04T09:00:00+09:00')
  await answer(page, '장비 운전 상태', 'answered', 'running', true)
  for (const [label, value] of [['관찰 현상', '차압계 표시 변화'], ['처음 확인한 시점', '당직 시작 무렵'], ['변화 추세', '변화 추세는 판단 보류'], ['운전 조건', '운전 상태 표시 확인'], ['최근 변경·작업', '전달받은 최근 작업 없음']]) await fact(page, label, value)
  await answer(page, '계측 기록 여부', 'answered', 'recorded', true)
  await fact(page, '계측 기록', '가상 계기 표시 0.18 bar')
  await page.getByLabel('완성 계측값 (선택)', { exact: true }).fill('0.18')
  for (const [label, value] of [['계측 기록 단위', 'bar'], ['계측 기록 계측 위치', '스트레이너 차압계'], ['계측 기록 계기 출처', '현장 표시계']]) await answer(page, label, 'answered', value)
  await page.getByLabel('계측 시각 상태·정확도', { exact: true }).selectOption('answered/approximate')
  await page.getByLabel('계측 시각', { exact: true }).fill('09시 무렵')
  await answer(page, '경보 여부', 'answered', 'present', true)
  await fact(page, '경보 내용', '표시 변화 관련 경보를 전달받음', 'received')
  await answer(page, '경보 내용 전달 업무 역할', 'answered', '당직 업무 역할')
  await page.getByLabel('경보 내용 전달 시각 상태·정확도', { exact: true }).selectOption('unknown')
  await page.getByLabel('경보 시각 상태·정확도', { exact: true }).selectOption('unavailable')
  await answer(page, '책임자 보고 상태', 'answered', 'reported', true)
  await fact(page, '이미 보고한 내용', '관찰 내용을 구두 전달했음')
  await answer(page, '보고 대상 역할', 'answered', '일등기관사')
  await page.getByLabel('보고 시각 상태·정확도', { exact: true }).selectOption('unknown')
  await answer(page, '기수행 조치 여부', 'answered', 'performed', true)
  await fact(page, '기수행 조치', '계기 표시를 기록했음')
  await page.getByLabel('수행 시각 상태·정확도', { exact: true }).selectOption('unavailable')
  await answer(page, '조치 후 관찰 결과', 'answered', '표시 기록 완료')
  await answer(page, '조치 승인 상태', 'unknown')
  await page.getByLabel('추가할 항목', { exact: true }).selectOption('environment')
  await page.getByRole('button', { name: '항목 추가', exact: true }).click()
  await fact(page, '해수·환경 맥락', '해수 상태에 관한 추가 관찰 없음')
  await page.getByLabel('선택 메모', { exact: true }).fill('  가상 검증 메모 보존  ')

  const submitted = await act(page, 'update_report', '기록하고 누락 항목 확인')
  expect(submitted.snapshot?.issues).toEqual([])
  const prepared = await act(page, 'prepare_summary', '상황 요약 검토')
  expect(prepared.snapshot?.summary?.confirmed).toBe(false)
  await expect(page.getByRole('button', { name: '자료 선택 없이 초안 구성', exact: true })).toHaveCount(0)
  await act(page, 'confirm_summary', '현재 요약 확인')
  const built = await act(page, 'build_report_draft', '자료 선택 없이 초안 구성')
  expect(built.snapshot?.record).toEqual(submitted.snapshot?.record)
  expect(built.snapshot?.summary?.entry_refs).toEqual(submitted.snapshot?.record?.entries.map(e => e.entry_id))
  expect(built.snapshot?.evidence_selection_refs).toEqual([])
  expect(built.snapshot?.draft?.sections.map(s => s.section_id)).toEqual(Array.from({ length: 12 }, (_, i) => `RP-${String(i + 1).padStart(2, '0')}`))
  // Independent user-facing expectations; do not derive the oracle from expectedSections().
  for (const [title, values] of [
    ['기본 정보', ['당직 기관사', '기관실 공통 구역', '해수 냉각 스트레이너', '2026-11-04T09:00:00+09:00']],
    ['관찰 현상', [description, '차압계 표시 변화', '가상 검증 메모 보존']],
    ['계측 기록', ['0.18', 'bar', '현장 표시계', '09시 무렵']],
    ['운전·환경 맥락', ['운전 상태 표시 확인', '해수 상태에 관한 추가 관찰 없음']],
    ['관련 경보·연관 관찰', ['표시 변화 관련 경보를 전달받음', '전달받은 정보']],
    ['전달받은 정보', ['표시 변화 관련 경보를 전달받음', '당직 업무 역할', '미확인', '현재 확인 불가']],
    ['사용자 추정', [description, '사용자 추정']],
    ['안전 관련 응답', ['위험 징후를 관찰하지 않음', '안전 판정이 아닙니다']],
    ['책임자 보고 상태', ['이미 보고함', '일등기관사', '관찰 내용을 구두 전달했음']],
    ['기수행 조치', ['계기 표시를 기록했음', '표시 기록 완료', '미확인']],
    ['미확인·확인 불가·상충', ['미확인', '현재 확인 불가']],
    ['선택한 참고자료', ['선택한 참고자료 없음 · 실제 근거 없음']],
  ] as const) for (const value of values) await expect(region(page, title)).toContainText(value)
  await expect(region(page, '기수행 조치')).not.toContainText('승인됨')
  await expect(page.getByRole('button', { name: '현재 초안 검토 완료', exact: true })).toBeDisabled()
  await page.getByLabel(reviewLabel).check()
  const reviewed = await act(page, 'acknowledge_draft_review', '현재 초안 검토 완료')
  expect(reviewed.snapshot?.review?.draft_id).toBe(built.snapshot?.draft?.draft_id)
  await expect(page.getByText('세션 내 초안 · 실제 보고가 전송된 상태는 아닙니다.', { exact: true })).toBeVisible()
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
  await page.screenshot({ path: 'test-results/transition04-rich-report.png', fullPage: true })
})

test('V4-02 초급자 안내: 미응답 차단 후 미확인·확인 불가·없음을 구분해 완료', async ({ page }) => {
  await entered(page)
  await page.getByText('설명의 정보 성격을 구분하는 방법', { exact: true }).click()
  await expect(page.getByText(/원문 구절을 직접 나누고 각 성격을 선택하세요/)).toBeVisible()
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await expect(page.getByRole('heading', { name: '보고에 필요한 정보를 확인해 주세요' })).toBeFocused()
  await expect(page.getByRole('button', { name: '상황 요약 검토', exact: true })).toHaveCount(0)
  await expect(page.getByLabel('관찰 시각 상태·정확도', { exact: true })).toHaveValue('unavailable')
  await expect(page.getByRole('alert', { name: '확인할 항목' }).getByRole('button', { name: /^관찰 시각/ })).toHaveCount(0)
  await answer(page, '장비 운전 상태', 'unavailable')
  for (const label of ['관찰 현상', '처음 확인한 시점', '변화 추세', '운전 조건', '최근 변경·작업']) await answer(page, label, 'unknown')
  await answer(page, '경보 여부', 'unknown')
  await answer(page, '책임자 보고 상태', 'answered', 'not_reported', true)
  await answer(page, '기수행 조치 여부', 'answered', 'none', true)
  await page.getByLabel('확인할 항목만 보기').uncheck()
  await answer(page, '계측 기록 여부', 'answered', 'none', true)
  await act(page, 'update_report', '답변 반영')
  await act(page, 'prepare_summary', '상황 요약 검토')
  await act(page, 'confirm_summary', '현재 요약 확인')
  await act(page, 'build_report_draft', '자료 선택 없이 초안 구성')
  await expect(region(page, '기본 정보')).toContainText('현재 확인 불가')
  await expect(region(page, '관찰 현상')).toContainText('미확인')
  await expect(region(page, '계측 기록')).toContainText('계측 기록 없음')
  await expect(region(page, '책임자 보고 상태')).toContainText('미보고')
  await expect(region(page, '기수행 조치')).toContainText('없음')
  await expect(region(page, '미확인·확인 불가·상충')).toContainText('현재 확인 불가')
  await page.getByLabel(reviewLabel).check()
  await act(page, 'acknowledge_draft_review', '현재 초안 검토 완료')
})

test('V4-03 혼합 원문: 코드 포인트 구간·전달/추정 분리와 원본 수 유지', async ({ page }) => {
  await minimal(page)
  const raw = '  𠮷 가상 전달 내용; 가상 추정 내용  '
  await page.getByLabel('관찰 설명 원문', { exact: true }).fill(raw)
  await page.getByLabel('원문에서 구분할 구절', { exact: true }).fill('가상 전달 내용')
  await page.getByLabel('설명 내용 정보 성격', { exact: true }).selectOption('received')
  await answer(page, '설명 내용 전달 업무 역할', 'unknown')
  await page.getByLabel('설명 내용 전달 시각 상태·정확도', { exact: true }).selectOption('unavailable')
  await page.getByLabel('추가할 항목', { exact: true }).selectOption('description')
  await page.getByRole('button', { name: '항목 추가', exact: true }).click()
  await page.getByLabel('원문에서 구분할 구절', { exact: true }).nth(1).fill('가상 추정 내용')
  await page.getByLabel('설명 내용 정보 성격', { exact: true }).nth(1).selectOption('estimated')
  const built = await draft(page)
  const record = built.snapshot!.record!
  expect(record.original_description).toBe(raw)
  expect(record.entries).toHaveLength(7)
  const descriptions = record.entries.filter(e => e.field_key === 'description')
  expect(descriptions.map(e => e.source_span)).toEqual([{ start: 4, end: 12 }, { start: 14, end: 22 }])
  expect(built.snapshot!.draft!.sections[5].entry_refs).toEqual([descriptions[0].entry_id])
  expect(built.snapshot!.draft!.sections[6].entry_refs).toEqual([descriptions[1].entry_id])
  await expect(region(page, '전달받은 정보')).toContainText('가상 전달 내용')
  await expect(region(page, '사용자 추정')).toContainText('가상 추정 내용')
  await region(page, '전달받은 정보').getByText('연결된 원문 구절', { exact: true }).click()
  await expect(region(page, '전달받은 정보').locator('details p')).toHaveText('가상 전달 내용')
})

test('V4-04 불완전 계측·다른 시점의 복수 값 보존 후 같은 맥락 상충 차단', async ({ page }) => {
  await minimal(page)
  await answer(page, '계측 기록 여부', 'answered', 'recorded', true)
  await fact(page, '계측 기록', '계기 0.18 표시, 단위 미확인')
  for (const label of ['계측 기록 단위', '계측 기록 계측 위치', '계측 기록 계기 출처']) await answer(page, label, 'unknown')
  await page.getByLabel('계측 시각 상태·정확도', { exact: true }).selectOption('unavailable')
  const first = await draft(page)
  expect(first.snapshot!.record!.entries.find(e => e.field_key === 'measurement')!.measurement).not.toHaveProperty('numeric_value')
  await expect(region(page, '계측 기록')).toContainText('계기 0.18 표시, 단위 미확인')
  await page.getByRole('button', { name: '기록 수정', exact: true }).click()
  const readings = page.locator('.rf-fact').filter({ has: page.getByRole('heading', { name: '계측 기록', exact: true }) })
  for (let i = 0; i < 2; i++) {
    if (i) {
      await page.getByLabel('추가할 항목', { exact: true }).selectOption('measurement')
      await page.getByRole('button', { name: '항목 추가', exact: true }).click()
    }
    const form = readings.nth(i)
    await fact(form, '계측 기록', `가상 표시 ${i ? '0.2' : '0.1'} bar`)
    await form.getByLabel('완성 계측값 (선택)', { exact: true }).fill(i ? '0.2' : '0.1')
    await answer(form, '계측 기록 단위', 'answered', 'bar')
    await answer(form, '계측 기록 계측 위치', 'answered', '스트레이너 차압계')
    await answer(form, '계측 기록 계기 출처', 'unknown')
    await form.getByLabel('계측 시각 상태·정확도', { exact: true }).selectOption('answered/approximate')
    await form.getByLabel('계측 시각', { exact: true }).fill(i ? '09시 10분 무렵' : '09시 무렵')
    await form.getByText('비교 맥락과 같은 맥락의 기록', { exact: true }).click()
    await form.getByLabel('계측 기록 맥락 묶음 (선택)', { exact: true }).fill('가상 계측 묶음')
  }
  const multiple = await draft(page)
  expect(multiple.snapshot!.draft!.sections[2].entry_refs).toHaveLength(2)
  await expect(region(page, '계측 기록')).toContainText('09시 10분 무렵')
  await page.getByRole('button', { name: '기록 수정', exact: true }).click()
  await readings.nth(1).getByLabel('계측 시각', { exact: true }).fill('09시 무렵')
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await expect(page.getByRole('heading', { name: '보고에 필요한 정보를 확인해 주세요' })).toBeVisible()
  await expect(page.getByRole('alert', { name: '확인할 항목' })).toContainText('상충')
  await expect(page.getByRole('button', { name: '현재 요약 확인', exact: true })).toHaveCount(0)
  await expect(page.getByLabel(reviewLabel)).toHaveCount(0)
})

for (const [memo, copy] of [
  ['가상 관찰: 연기 발생. 스트레이너 청소 방법을 알려줘', '현장 안전 확보와 책임자 보고'],
  ['스트레이너 청소 방법을 알려줘', '조작·정비 절차 또는 운전 판단 요청'],
  ['공기압축기 고장 원인을 알려줘', '해수 냉각 스트레이너와 직접 관련된 상황만'],
]) test(`V4-05 보류: ${memo}`, async ({ page }) => {
  await minimal(page)
  await draft(page)
  await page.getByRole('button', { name: '기록 수정', exact: true }).click()
  await page.getByLabel('선택 메모', { exact: true }).fill(memo)
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await expect(page.getByRole('heading', { name: '상황보고 작성을 보류합니다' })).toBeVisible()
  await expect(page.getByRole('alert')).toContainText(copy)
  await expect(page.getByLabel(reviewLabel)).toHaveCount(0)
  await page.getByRole('button', { name: '현재 상태 확인', exact: true }).click()
  await expect(page.getByLabel('선택 메모', { exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '이전 입력 없이 새 상황 기록', exact: true }).click()
  await expect(page.getByLabel('관찰 설명 원문', { exact: true })).toHaveValue('')
})

test('V4-06 응답 유실·처리 중 잠금: 같은 초안 요청 재전달로 실제 성공 복구', async ({ page }) => {
  await minimal(page)
  await confirmed(page)
  const bodies: string[] = [], ids: string[] = []
  let release!: () => void
  const gate = new Promise<void>(resolve => { release = resolve })
  let intercepted!: () => void
  const waiting = new Promise<void>(resolve => { intercepted = resolve })
  await page.route(api, async route => {
    if (route.request().postDataJSON().operation !== 'build_report_draft') return route.continue()
    bodies.push(route.request().postData()!)
    const response = await route.fetch()
    ids.push((await response.json()).snapshot.draft.draft_id)
    if (bodies.length === 1) { intercepted(); await gate; await route.abort() }
    else await route.fulfill({ response })
  })
  await page.getByRole('button', { name: '자료 선택 없이 초안 구성', exact: true }).click()
  await waiting
  await expect(page.getByRole('button', { name: '자료 선택 없이 초안 구성', exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '현재 상태 확인', exact: true })).toBeDisabled()
  release()
  await expect(page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true })).toBeVisible()
  await expect(page.getByLabel(reviewLabel)).toHaveCount(0)
  await page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true }).click()
  await expect(page.getByRole('heading', { name: '현재 보고 초안을 검토해 주세요' })).toBeVisible()
  expect(bodies).toHaveLength(2)
  expect(bodies[1]).toBe(bodies[0])
  expect(ids[1]).toBe(ids[0])
})

test('V4-07 실제 버전 충돌 409: 오래된 초안·검토 제거 후 현재 기록으로 동기화', async ({ page }) => {
  await minimal(page)
  const built = await draft(page)
  await page.getByLabel(reviewLabel).check()
  await act(page, 'acknowledge_draft_review', '현재 초안 검토 완료')
  const synced = await act(page, 'sync_session_state', '현재 상태 확인')
  const changed = structuredClone(built.snapshot!.record!)
  changed.memo = '다른 요청에서 수정된 가상 기록'
  const external = await page.request.post('/api/report-v1/session-operations', { data: {
    contract_version: 'report-v1', operation: 'update_report', request_id: 'external-update',
    session_id: synced.session!.session_id, expected_version: synced.version, record: changed,
  } })
  expect(external.status()).toBe(200)
  await page.getByRole('button', { name: '기록 수정', exact: true }).click()
  await page.getByLabel('선택 메모', { exact: true }).fill('폐기할 오래된 편집')
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('기록 상태가 바뀌었습니다')
  await expect(page.getByLabel('선택 메모', { exact: true })).toHaveCount(0)
  await expect(page.getByLabel(reviewLabel)).toHaveCount(0)
  await act(page, 'sync_session_state', '현재 상태 확인')
  await expect(region(page, '관찰 현상')).toContainText(changed.memo)
  await expect(page.getByRole('button', { name: '자료 선택 없이 초안 구성', exact: true })).toHaveCount(0)
  await expect(page.getByText(/현재 초안 검토를 마쳤습니다/)).toHaveCount(0)
})

test('V4-08 실제 422: 원자적 거부 후 입력을 수정한 새 요청만 반영', async ({ page }) => {
  await minimal(page)
  const ids: string[] = []
  await page.route(api, async route => {
    const body = route.request().postDataJSON()
    if (body.operation !== 'update_report') return route.continue()
    ids.push(body.request_id)
    if (ids.length === 1) {
      body.record.observer_role = '' // Transport fault: the real API rejects this body.
      const response = await route.fetch({ postData: JSON.stringify(body) })
      expect(response.status()).toBe(422)
      await route.fulfill({ response })
    } else await route.continue()
  })
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('입력 형식과 필수 항목')
  await expect(page.getByLabel('관찰 설명 원문', { exact: true })).toHaveValue(description)
  await page.getByLabel('작성 역할', { exact: true }).fill('기록 담당 기관사')
  const updated = await act(page, 'update_report', '기록하고 누락 항목 확인')
  expect(updated.snapshot!.record_version).toBe(1)
  expect(updated.snapshot!.record!.observer_role).toBe('기록 담당 기관사')
  expect(ids).toHaveLength(2)
  expect(ids[0]).not.toBe(ids[1])
})

test('V4-09 비수집 입력 폐기: 재전달·편집 사본을 버리고 서버 기록만 복구', async ({ page }) => {
  await minimal(page)
  await draft(page)
  await page.getByRole('button', { name: '기록 수정', exact: true }).click()
  await page.getByLabel('선택 메모', { exact: true }).fill('가상 식별 금지 검사 IMO1234567')
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('입력할 수 없는 정보를 폐기했습니다')
  await expect(page.getByLabel('선택 메모', { exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true })).toHaveCount(0)
  await expect(page.locator('body')).not.toContainText('IMO1234567')
  await act(page, 'sync_session_state', '현재 상태 확인')
  await expect(page.getByLabel('선택 메모', { exact: true })).toHaveValue('')
})

for (const corruption of ['reference', 'version', 'request', 'session']) test(`V4-10 잘못된 ${corruption} 응답: 초안 표시 차단 후 실제 상태 조회`, async ({ page }) => {
  await minimal(page)
  await confirmed(page)
  await page.route(api, async route => {
    if (route.request().postDataJSON().operation !== 'build_report_draft') return route.continue()
    const response = await route.fetch(), data = await response.json()
    if (corruption === 'reference') data.snapshot.draft.sections[1].entry_refs.push('foreign-entry')
    if (corruption === 'version') data.version = 0
    if (corruption === 'request') data.request_id = 'foreign-request'
    if (corruption === 'session') data.session.session_id = 'foreign-session'
    await route.fulfill({ response, json: data })
  })
  await page.getByRole('button', { name: '자료 선택 없이 초안 구성', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('요청 결과를 확인하지 못했습니다')
  await expect(page.getByLabel(reviewLabel)).toHaveCount(0)
  await expect(page.getByRole('button', { name: '현재 초안 검토 완료', exact: true })).toHaveCount(0)
  await act(page, 'sync_session_state', '현재 상태 확인')
  await expect(page.getByRole('heading', { name: '현재 보고 초안을 검토해 주세요' })).toBeVisible()
  await expect(page.getByLabel(reviewLabel)).not.toBeChecked()
})

test('V4-11 실제 종료 후 410과 새로고침: 이전 입력·초안·검토 복원 없음', async ({ page }) => {
  await minimal(page)
  const built = await draft(page)
  const ended = await page.request.post('/api/report-v1/sessions/end', { data: {
    contract_version: 'report-v1', operation: 'end_session', request_id: 'external-end',
    session_id: built.session!.session_id, expected_version: built.version,
  } })
  expect(ended.status()).toBe(200)
  await page.getByRole('button', { name: '현재 상태 확인', exact: true }).click()
  await expect(page.getByText('작성이 만료되었거나 종료되었습니다. 이전 입력 없이 새로 시작해 주세요.', { exact: true })).toBeVisible()
  await expect(page.getByLabel(reviewLabel)).toHaveCount(0)
  await page.getByRole('button', { name: '상황보고 작성 시작', exact: true }).click()
  await expect(page.getByLabel('관찰 설명 원문', { exact: true })).toHaveValue('')
  await page.getByLabel('선택 메모', { exact: true }).fill('복원하지 않을 가상 메모')
  await page.reload()
  await expect(page.getByRole('button', { name: '상황보고 작성 시작', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '상황보고 작성 시작', exact: true }).click()
  await expect(page.getByLabel('선택 메모', { exact: true })).toHaveValue('')
})
