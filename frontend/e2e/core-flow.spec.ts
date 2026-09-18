import { expect, test } from '@playwright/test'

test('대표 상황 정리 흐름을 보고 초안까지 따라간다', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByRole('heading', { name: '무엇을 도와드릴까요?' })).toBeVisible()
  await page.screenshot({ path: 'test-results/visual-start.png', fullPage: true })
  await page.getByRole('button', { name: /상황 정리 시작/ }).click()
  await page.getByLabel(/관찰한 내용/).fill('스트레이너 전후 차압 표시가 이전보다 커졌습니다.')
  await page.getByLabel('장비명 또는 위치').fill('기관실 해수 스트레이너')
  await page.getByLabel('관찰 시점').fill('약 20분 전')
  await page.getByLabel('현재 관찰되지 않음').check()
  await page.getByRole('button', { name: /입력 내용 확인/ }).click()

  for (let index = 0; index < 2; index += 1) {
    await page.getByRole('button', { name: '모름' }).click()
    await page.getByRole('button', { name: /답변 기록하고 다음으로/ }).click()
  }
  await page.getByRole('button', { name: '모름' }).click()
  await page.getByRole('button', { name: /답변 기록하고 요약 보기/ }).click()
  await page.getByRole('button', { name: '이 구분대로 요약 확인' }).click()
  await page.getByRole('button', { name: /관련 지식·사례 보기/ }).click()

  await expect(page.getByRole('heading', { name: '현재 상황과 관련된 자료' })).toBeVisible()
  await page.getByRole('button', { name: /근거 상세 보기/ }).first().click()
  await expect(page.getByText('FIXTURE-STR-001')).toBeVisible()
  await page.getByRole('button', { name: '보고 초안에 참고 근거로 포함' }).click()

  await expect(page.getByRole('heading', { name: '책임자 전달용 보고 초안' })).toBeVisible()
  await expect(page.getByRole('heading', { name: '책임자 전달용 보고 초안' })).toBeFocused()
  await expect(page.getByText('FIXTURE-STR-001')).toBeVisible()
  await expect(page.getByText('검토용 · 저장 또는 전송되지 않음')).toBeVisible()
  await page.screenshot({ path: 'test-results/visual-report.png' })
})

test('안전 우려는 일반 질문보다 우선한다', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: /상황 정리 시작/ }).click()
  await page.getByLabel(/관찰한 내용/).fill('스트레이너 주변에서 누수를 관찰했습니다.')
  await page.getByLabel('관찰됨').check()
  await page.getByRole('button', { name: /입력 내용 확인/ }).click()

  await expect(page.getByRole('heading', { name: '안전 확인이 먼저 필요한 상황입니다' })).toBeVisible()
  await expect(page.getByText(/원인 탐색과 조작·정비 안내를 보류/)).toBeVisible()
})
