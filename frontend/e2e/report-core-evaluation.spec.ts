import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { reviewLabel, reportReady } from './report-search-helpers'

// Synthetic software/content inspection only. No inference, real users or data.
const operations = new WeakMap<Page, string[]>()
const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

test.beforeEach(({ page }) => {
  const seen: string[] = []
  operations.set(page, seen)
  page.on('request', r => {
    if (!r.url().includes('/api/')) return
    const body = r.postDataJSON() as { operation?: string } | null
    seen.push(body?.operation ?? 'unknown')
  })
})
test.afterEach(({ page }) => {
  expect(operations.get(page)).not.toContain('request_search_assistance')
  expect(operations.get(page)).not.toContain('request_interpretation')
})

async function answer(page: Page, label: string, resolution: string, value?: string, choice = false) {
  await page.getByLabel(`${label} 답변 상태`, { exact: true }).selectOption(resolution)
  if (value !== undefined) {
    const input = page.getByLabel(label, { exact: true })
    if (choice) await input.selectOption(value)
    else await input.fill(value)
  }
}
async function fact(page: Page, label: string, text: string, quality = 'observed') {
  await answer(page, label, 'answered', text)
  await page.getByLabel(`${label} 정보 성격`, { exact: true }).selectOption(quality)
}
async function build(page: Page) {
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await page.getByRole('button', { name: '상황 요약 검토', exact: true }).click()
  await page.getByRole('button', { name: '현재 요약 확인', exact: true }).click()
  await page.getByRole('button', { name: '자료 선택 없이 초안 구성', exact: true }).click()
}
async function observe(page: Page, info: TestInfo, name: string) {
  const sections = page.locator('.rf-preview-sections > section')
  const data = await sections.evaluateAll(nodes => nodes.map(node => ({
    title: node.getAttribute('aria-label'), text: (node as HTMLElement).innerText,
    top: Math.round(node.getBoundingClientRect().top + window.scrollY),
    height: Math.round(node.getBoundingClientRect().height),
  })))
  await info.attach(name, { body: JSON.stringify({ sections: data, operations: operations.get(page),
    viewport: page.viewportSize(), synthetic_only: true, actual_user_observation: false }), contentType: 'application/json' })
}
async function capture(page: Page, info: TestInfo, name: string) {
  await page.screenshot({ path: info.outputPath(`${name}.png`) })
  await info.attach(name, { path: info.outputPath(`${name}.png`), contentType: 'image/png' })
}

test('C7-01 책임자 관점: 전달·계측·이미 보고함·승인 미확인·현재 검토 구분', async ({ page }, info) => {
  await reportReady(page)
  await page.getByRole('button', { name: '기록 수정', exact: true }).click()
  await page.getByLabel('관찰 시각 상태·정확도', { exact: true }).selectOption('answered/approximate')
  await page.getByLabel('관찰 시각', { exact: true }).fill('2026-11-04 09시 무렵')
  await fact(page, '관찰 현상', '가상 관찰: 차압계 표시 변화')
  await fact(page, '처음 확인한 시점', '가상 당직 중 처음 인지')
  await answer(page, '계측 기록 여부', 'answered', 'recorded', true)
  await fact(page, '계측 기록', '가상 계기 표시 0.27 bar')
  await page.getByLabel('완성 계측값 (선택)', { exact: true }).fill('0.27')
  for (const [label, value] of [['계측 기록 단위', 'bar'], ['계측 기록 계측 위치', '스트레이너 차압계'], ['계측 기록 계기 출처', '현장 표시계']]) await answer(page, label, 'answered', value)
  await page.getByLabel('계측 시각 상태·정확도', { exact: true }).selectOption('answered/approximate')
  await page.getByLabel('계측 시각', { exact: true }).fill('09시 무렵')
  await answer(page, '경보 여부', 'answered', 'present', true)
  await fact(page, '경보 내용', '가상 경보 표시를 전달받음', 'received')
  await answer(page, '경보 내용 전달 업무 역할', 'answered', '당직 기관사')
  await page.getByLabel('경보 내용 전달 시각 상태·정확도', { exact: true }).selectOption('unknown')
  await page.getByLabel('경보 시각 상태·정확도', { exact: true }).selectOption('unavailable')
  await answer(page, '책임자 보고 상태', 'answered', 'reported', true)
  await fact(page, '이미 보고한 내용', '가상 관찰 내용을 구두 전달했음')
  await answer(page, '보고 대상 역할', 'answered', '일등기관사')
  await page.getByLabel('보고 시각 상태·정확도', { exact: true }).selectOption('unknown')
  await answer(page, '기수행 조치 여부', 'answered', 'performed', true)
  await fact(page, '기수행 조치', '계기 표시를 기록했음')
  await page.getByLabel('수행 시각 상태·정확도', { exact: true }).selectOption('unavailable')
  await answer(page, '조치 후 관찰 결과', 'answered', '표시 기록 완료')
  await answer(page, '조치 승인 상태', 'unknown')
  await build(page)

  const overview = region(page, '보고 초안 한눈에 보기')
  await expect(overview).toBeInViewport({ ratio: 1 })
  for (const text of ['가상 관찰: 차압계 표시 변화', '직접 관찰', '2026-11-04 09시 무렵', '이미 보고함', '남은 확인 사항']) {
    await expect(overview).toContainText(text)
  }
  await expect(overview.getByRole('link', { name: '관찰 현상 상세 보기' })).toHaveAttribute('href', '#report-RP-02')
  await overview.getByRole('link', { name: /확인 사항 \d+개 보기/ }).click()
  const unresolved = region(page, '미확인·확인 불가·상충')
  await expect(unresolved).toBeInViewport()
  await expect(unresolved).not.toContainText('계기 표시를 기록했음')
  await unresolved.getByRole('link', { name: '기수행 조치 · 승인 상태' }).click()
  await expect(region(page, '기수행 조치')).toBeInViewport()

  for (const [title, expected] of [
    ['기본 정보', ['당직 기관사', '해수 냉각 스트레이너', '2026-11-04 09시 무렵']],
    ['관찰 현상', ['가상 관찰: 차압계 표시 변화', '직접 관찰']],
    ['계측 기록', ['0.27', 'bar', '스트레이너 차압계', '현장 표시계', '09시 무렵']],
    ['전달받은 정보', ['가상 경보 표시를 전달받음', '전달받은 정보', '당직 기관사', '미확인']],
    ['사용자 추정', ['가상 보고 기록: 표시 변화', '사용자 추정']],
    ['책임자 보고 상태', ['이미 보고함', '일등기관사', '가상 관찰 내용을 구두 전달했음', '미확인']],
    ['기수행 조치', ['계기 표시를 기록했음', '표시 기록 완료', '미확인']],
    ['미확인·확인 불가·상충', ['미확인', '현재 확인 불가']],
    ['선택한 참고자료', ['실제 근거 없음']],
  ] as const) for (const text of expected) await expect(region(page, title)).toContainText(text)
  await expect(region(page, '기수행 조치')).not.toContainText('승인됨')
  await expect(page.getByText('세션 내 초안 · 실제 보고가 전송된 상태는 아닙니다.', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '현재 초안 검토 완료', exact: true })).toBeDisabled()
  await observe(page, info, 'rich-report-reading')
  await page.evaluate(() => window.scrollTo(0, 0))
  await capture(page, info, 'report-overview')
  await region(page, '계측 기록').scrollIntoViewIfNeeded()
  await capture(page, info, 'report-measurement')
  await region(page, '책임자 보고 상태').scrollIntoViewIfNeeded()
  await capture(page, info, 'report-status')
  await region(page, '미확인·확인 불가·상충').scrollIntoViewIfNeeded()
  await capture(page, info, 'report-unknowns')
  await page.getByLabel(reviewLabel).check()
  await page.getByRole('button', { name: '현재 초안 검토 완료', exact: true }).click()
  await expect(page.getByText('현재 초안 검토를 마쳤습니다. 내용 변경 시 다시 검토해야 합니다.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '기록 수정', exact: true }).click()
  await page.getByLabel('선택 메모', { exact: true }).fill('가상 내용 검토 후 추가한 메모')
  await build(page)
  await expect(region(page, '관찰 현상')).toContainText('가상 내용 검토 후 추가한 메모')
  await expect(page.getByLabel(reviewLabel)).not.toBeChecked()
  await expect(page.getByRole('button', { name: '현재 초안 검토 완료', exact: true })).toBeDisabled()
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
})

test('C7-02 미확인 중심 초안: 작성 완료와 내용 충분성을 혼동하지 않음', async ({ page }, info) => {
  await reportReady(page)
  await page.getByRole('button', { name: '자료 선택 없이 초안 구성', exact: true }).click()
  const overview = region(page, '보고 초안 한눈에 보기')
  await expect(overview).toBeInViewport({ ratio: 1 })
  await expect(overview).toContainText('미확인')
  await expect(overview).toContainText('현재 확인 불가')
  await expect(region(page, '계측 기록')).toContainText('미확인')
  await expect(region(page, '계측 기록')).toContainText('상세 계측 기록 미입력')
  await expect(region(page, '계측 기록')).not.toContainText('계측 기록 없음')
  await expect(region(page, '기본 정보')).toContainText('현재 확인 불가')
  await expect(region(page, '관찰 현상')).toContainText('미확인')
  await expect(region(page, '책임자 보고 상태')).toContainText('미확인')
  await expect(region(page, '미확인·확인 불가·상충')).toContainText('미확인')
  await expect(region(page, '선택한 참고자료')).toContainText('선택한 참고자료 없음 · 실제 근거 없음')
  await observe(page, info, 'unknown-report-reading')
  await page.getByLabel(reviewLabel).check()
  await page.getByRole('button', { name: '현재 초안 검토 완료', exact: true }).click()
  await expect(page.getByText('현재 초안 검토를 마쳤습니다. 내용 변경 시 다시 검토해야 합니다.', { exact: true })).toBeVisible()
  await expect(region(page, '관찰 현상')).toContainText('미확인')
  // This observation is an evaluation limitation, not a claim of useful content.
})
