import { expect, test } from '@playwright/test'

for (const [label, flow] of [['상황 정리 시작', '상황 정리'], ['지식 찾기 시작', '지식 찾기']]) {
  test(`실제 로컬 API ${flow} 세션의 시작·동기화·종료`, async ({ page }) => {
    test.setTimeout(30000)
    const posts: string[] = []
    page.on('request', req => { if (req.url().includes('/api/')) posts.push(req.url()) })
    await page.goto('/legacy.html')
    await expect(page.getByRole('heading', { name: '무엇을 도와드릴까요?' })).toBeVisible()
    const startResponse = page.waitForResponse(r => r.url().endsWith('/api/v1/sessions/start'))
    await page.getByRole('button', { name: new RegExp(label) }).click()
    const started = await (await startResponse).json()
    await expect(page.getByRole('heading', { name: '로컬 서버 세션 연결' })).toBeVisible()
    await expect(page.getByText(flow, { exact: true })).toBeVisible()
    await expect(page.getByRole('button', { name: '현재 상태 확인' })).toBeEnabled()
    await page.getByRole('button', { name: '현재 상태 확인' }).click()
    await expect(page.getByText('현재 세션 상태를 확인했습니다.')).toBeVisible()
    await expect(page.getByText(flow === '상황 정리' ? '상황 정리·가상 검색·보고 초안' : '가상 자료 직접 검색', { exact: true })).toBeVisible()
    await expect(page.getByLabel('찾고 싶은 내용', { exact: true })).toHaveCount(flow === '상황 정리' ? 0 : 1)
    await expect(page.getByLabel('관찰한 내용')).toHaveCount(flow === '상황 정리' ? 1 : 0)
    await page.screenshot({ path: `test-results/phase74-${flow === '상황 정리' ? 'situation' : 'knowledge'}.png`, fullPage: true })
    await page.getByRole('button', { name: '세션 종료', exact: true }).click()
    await expect(page.getByText('서버 세션을 종료했습니다. 이전 입력은 복원되지 않습니다.')).toBeVisible()
    const unavailable = await page.evaluate(async sessionId => {
      const response = await fetch('/api/v1/session-operations', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
          contract_version: 'v1', operation: 'sync_session_state', request_id: 'verify-ended',
          session_id: sessionId, client_screen: 'SC-01', payload: {},
        }),
      })
      return response.status
    }, started.session.session_id)
    expect(unavailable).toBe(410)
    expect(posts.every(url => !url.includes(started.session.session_id))).toBe(true)
    expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
    expect(await page.context().cookies()).toEqual([])
  })
}
