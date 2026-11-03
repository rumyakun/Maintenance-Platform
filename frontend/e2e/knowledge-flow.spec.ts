import { expect, test } from '@playwright/test'
import { confirmed, search, select, report } from './flow-helpers'

const title = '해수 스트레이너 차압 변화 관찰 기록 예시'

test('직접 검색은 실제 가상 결과만 표시하고 선택·보고·원문 열기를 제공하지 않는다', async ({ page }) => {
  await page.goto('/legacy.html')
  await page.getByRole('button', { name: /지식 찾기 시작/ }).click()
  await page.getByLabel('찾고 싶은 내용', { exact: true }).fill('가상 차압 관찰 기록을 찾습니다.')
  await search(page)
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
  await expect(page.getByText('가상 검증자료 1건', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '근거 상세 보기', exact: true }).click()
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
  await expect(page.getByText('가상 자료에는 실제 원문이 없습니다.', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '보고 초안에 가상 자료 선택', exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '보고 초안 생성', exact: true })).toHaveCount(0)
  await expect(page.getByRole('link', { name: /원문/ })).toHaveCount(0)
  await page.screenshot({ path: 'test-results/phase74-direct-evidence.png', fullPage: true })
  await page.getByRole('button', { name: '검색 결과로 돌아가기', exact: true }).click()
  await expect(page.getByLabel('검색에 사용할 단어', { exact: true })).toHaveValue('차압')
  await search(page, '일치하지않는가상검색어')
  await expect(page.getByText('가상 검증자료 0건', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: title, exact: true })).toHaveCount(0)
  await search(page, '보고', 'maintenance_knowledge')
  await expect(page.getByRole('heading', { name: '스트레이너 관련 보고 항목 구성 예시', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('확정 상황 검색·명시적 선택·참조 보고·검토 후 종료를 실제 API로 연결한다', async ({ page }) => {
  await confirmed(page)
  await page.getByRole('button', { name: '상황 기반 지식 검색', exact: true }).click()
  await page.getByText('검색 맥락으로 참고할 현재 기록 선택', { exact: true }).click()
  await page.getByLabel(/변화 양상 · 추정 · 가상 추정/).check()
  await search(page)
  await page.getByRole('button', { name: '현재 상태 확인', exact: true }).click()
  await expect(page.getByLabel('검색에 사용할 단어', { exact: true })).toHaveValue('차압')
  await select(page)
  await report(page)
  const preview = page.locator('.report-preview')
  await expect(preview.getByText('가상 추정: 이전 기록과 비교 필요', { exact: true })).toBeVisible()
  await expect(preview.getByText('실제 근거 없음', { exact: true })).toBeVisible()
  await expect(preview.getByRole('heading', { name: title, exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '검토 마치고 세션 종료', exact: true })).toBeDisabled()
  await page.screenshot({ path: 'test-results/phase74-report.png', fullPage: true })
  await page.getByLabel('현재 초안의 품질 구분·미확인 정보·가상 자료 제한을 검토했습니다.', { exact: true }).check()
  await page.getByRole('button', { name: '검토 마치고 세션 종료', exact: true }).click()
  await expect(page.getByText(/서버 세션을 종료했습니다/)).toBeVisible()
  await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toHaveCount(0)
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
})

test('선택 제외·재검색·상황 수정은 현재 초안과 이전 참조를 지운다', async ({ page }) => {
  await confirmed(page)
  await page.getByRole('button', { name: '상황 기반 지식 검색', exact: true }).click()
  await search(page); await select(page); await report(page)
  await page.getByRole('button', { name: '선택에서 제외', exact: true }).click()
  await expect(page.getByRole('heading', { name: '보고 초안 준비', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '현재 초안 보기', exact: true })).toHaveCount(0)
  await report(page)
  await expect(page.locator('.report-preview').getByRole('heading', { name: title, exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '상황 기반 지식 검색', exact: true }).click()
  await search(page, '보고', 'maintenance_knowledge')
  await expect(page.getByRole('button', { name: '현재 초안 보기', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '상황 수정', exact: true }).click()
  await expect(page.getByRole('heading', { name: '추가 정보 확인', exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: '검색 결과', exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '보고 초안 생성', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('자료 선택 없는 초안도 실제 근거 공백을 명시한다', async ({ page }) => {
  await confirmed(page); await report(page)
  await expect(page.locator('.report-preview').getByText('실제 근거 없음', { exact: true })).toBeVisible()
  await expect(page.locator('.report-preview').getByText('선택한 가상 자료 없음', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('직접 검색에서 상황 전환은 이전 세션 종료 후 빈 입력으로 시작한다', async ({ page }) => {
  const requests: { operation: string; session_id?: string; payload: unknown }[] = []
  page.on('request', request => { if (request.url().includes('/api/v1/') && request.method() === 'POST') requests.push(request.postDataJSON()) })
  await page.goto('/legacy.html')
  await page.getByRole('button', { name: /지식 찾기 시작/ }).click()
  await page.getByLabel('찾고 싶은 내용', { exact: true }).fill('가상 이전 검색 입력')
  await search(page)
  await page.getByRole('button', { name: '현재 세션 종료 후 내 상황 정리', exact: true }).click()
  await expect(page.getByLabel('관찰한 내용', { exact: true })).toHaveValue('')
  const endIndex = requests.findIndex(r => r.operation === 'end_session')
  expect(requests.slice(endIndex).map(r => r.operation)).toEqual(['end_session', 'start_session', 'choose_flow'])
  expect(requests[endIndex].payload).toEqual({})
  expect(requests.at(-1)!.session_id).not.toBe(requests[endIndex].session_id)
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
})

test('초안 검토 응답 유실은 같은 요청을 재전달하고 종료 요청만 남긴다', async ({ page }) => {
  await confirmed(page); await report(page)
  let lostBody = '', replayBody = '', acknowledgements = 0
  await page.route('**/api/v1/session-operations', async route => {
    if (route.request().postDataJSON().operation !== 'acknowledge_draft_review') { await route.continue(); return }
    acknowledgements++
    if (acknowledgements === 1) { lostBody = route.request().postData()!; await route.fetch(); await route.abort(); return }
    replayBody = route.request().postData()!; await route.continue()
  })
  await page.getByLabel('현재 초안의 품질 구분·미확인 정보·가상 자료 제한을 검토했습니다.', { exact: true }).check()
  await page.getByRole('button', { name: '검토 마치고 세션 종료', exact: true }).click()
  await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true }).click()
  await expect(page.getByText(/서버 세션을 종료했습니다/)).toBeVisible()
  expect(acknowledgements).toBe(2)
  expect(replayBody).toBe(lostBody)
})
