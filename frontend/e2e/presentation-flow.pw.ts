import { expect, test, type Page } from '@playwright/test'
import { startReport } from './report-search-helpers'

const measurementCard = '해수 스트레이너 차압 변화 관찰 기록 예시'
const reportingCard = '스트레이너 관련 보고 항목 구성 예시'
const maibCard = '스트레이너 이물질과 냉각수 흐름 감소'
const excludedCard = '조사에서 스트레이너 막힘 가설을 배제한 사례'
const perkoCard = 'PERKO 0594 복식 취수 스트레이너의 구성'
const references = (page: Page) => page.getByRole('region', { name: '공개 참고자료' })

async function openSample(page: Page) {
  await page.goto('/')
  await startReport(page)
  await expect(page.getByRole('heading', { name: '어떤 이상 현상이 있었나요?' })).toBeFocused()
  const observation = page.getByLabel('이상 현상', { exact: true })
  await expect(observation).toHaveValue('')
  await page.getByRole('button', { name: '가상 예시 입력' }).click()
  await expect(observation).toHaveValue(/차압계 표시가 오르내렸습니다/)
  await page.getByRole('button', { name: '근거 찾기' }).click()
  await expect(page.getByRole('heading', { name: '상황을 조금 더 알려 주세요' })).toBeFocused()
}

test('발표용 가상 사례에서 공개자료와 가상 자료를 검토하고 채택한 자료만 초안에 인용한다', async ({ page, request }) => {
  expect(await (await request.get('/healthz')).json()).toMatchObject({ mode: 'presentation', llm: 'simulated' })
  expect((await request.post('/api/interpretation-v1/session-operations', { data: {} })).status()).toBe(404)
  expect((await request.get('/legacy.html')).status()).toBe(404)
  await openSample(page)
  const answer = '운전 중이었습니다. 최근 조치와 반복 여부를 확인하지 못했습니다.'
  for (const button of await page.getByRole('button', { name: '이 항목은 모름' }).all()) await button.click()
  await page.getByLabel('이상을 확인했을 때 장비가 운전 중이었나요?', { exact: true }).fill(answer)
  await page.getByRole('button', { name: '답변하고 근거 찾기' }).click()
  await expect(page.getByRole('heading', { name: '근거 후보' })).toBeFocused()
  await expect(page.getByText('모의 추론으로 찾은 가상 검증자료')).toBeVisible()
  const publicCards = references(page)
  const openReference = async (title: string) => {
    const card = publicCards.locator('details').filter({ hasText: title })
    await card.getByText(title, { exact: true }).click()
    return card
  }
  const maib = await openReference(maibCard)
  await expect(maib).toContainText('차압 표시 변화만으로 같은 원인을 판단할 수 없다.')
  await maib.getByRole('button', { name: '제한 확인 후 채택' }).click()
  const perko = await openReference(perkoCard)
  await perko.getByRole('button', { name: '제한 확인 후 채택' }).click()
  const excluded = await openReference(excludedCard)
  const toggle = excluded.getByRole('button', { name: '제한 확인 후 채택' })
  await toggle.click()
  await expect(toggle).toHaveAttribute('aria-pressed', 'true')
  await toggle.click()
  await expect(publicCards).toContainText('채택 2건')
  const measurement = page.getByRole('article', { name: measurementCard })
  await measurement.getByText('자료 상세 및 적용 제한').click()
  await measurement.getByRole('button', { name: '제한 확인 후 채택' }).click()
  await page.getByRole('article', { name: reportingCard }).getByRole('button', { name: '폐기' }).click()
  await page.getByRole('button', { name: '보고 초안 만들기' }).click()
  await expect(page.getByRole('heading', { name: '보고 초안' })).toBeVisible()
  const content = page.getByRole('region', { name: '보고 내용' })
  await expect(content).toContainText(answer)
  await page.getByText('작성 정보 추가').click()
  await page.getByLabel('작성자 역할 (선택)').fill('당직 기관사')
  await page.getByRole('button', { name: '작성자 역할 반영' }).click()
  await expect(content).toContainText('당직 기관사')
  const selected = page.getByRole('region', { name: '채택한 참고자료' })
  await expect(selected).toContainText(measurementCard)
  await expect(selected).not.toContainText(reportingCard)
  await expect(selected).not.toContainText(excludedCard)
  await expect(selected).toContainText(maibCard)
  await expect(selected).toContainText('MAIB Safety Digest 1/2023')
  await expect(selected).toContainText('인쇄 4쪽, 사례 1')
  await expect(selected).toContainText('차압 표시 변화만으로 같은 원인을 판단할 수 없다.')
  await expect(selected).toContainText('기관 분야 전문가 검토 전')
  await expect(selected).toContainText('일반 참고 · 제조사 제품 설명')
  await expect(selected).toContainText('Product Description')
  await expect(selected.getByRole('listitem').filter({ hasText: maibCard }).getByRole('link', { name: '공식 원문 열기 (새 탭)' }))
    .toHaveAttribute('href', /2023-SD1-SafetyDigest\.pdf#page=6$/)
})

test('독립 검색에서 가상 자료와 공개 참고자료를 찾아볼 수 있다', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 710 })
  await page.goto('/')
  await expect(page.getByText('발표용 데모 · 모의 추론')).toBeVisible()
  await expect(page.getByRole('button')).toHaveCount(2)
  await page.getByRole('button', { name: '근거 자료 검색' }).click()
  await expect(page.getByRole('heading', { name: '근거 자료 검색' })).toBeFocused()
  const publicResults = references(page)
  await expect(publicResults.getByRole('heading')).toHaveText('공개 참고자료 · 5건')

  const search = async (query: string) => {
    await page.getByRole('searchbox', { name: '검색어' }).fill(query)
    await page.getByRole('button', { name: '검색', exact: true }).click()
    await expect(page.getByRole('region', { name: '검색 결과' })).toContainText(`‘${query}’ 검색 결과`)
  }
  await search('차압')
  await expect(page.getByRole('region', { name: '검색 결과' })).toContainText('가상 검증자료 1건')
  await expect(publicResults.getByRole('heading')).toHaveText('공개 참고자료 · 2건')
  await publicResults.getByText('스트레이너 이물질과 냉각수 흐름 감소', { exact: true }).click()
  await expect(publicResults.getByText('인쇄 4쪽, 사례 1', { exact: true })).toBeVisible()
  await expect(publicResults.getByRole('link', { name: '공식 원문 열기 (새 탭)' })).toHaveAttribute('href', /2023-SD1-SafetyDigest\.pdf#page=6$/)
  await publicResults.getByText('조사에서 스트레이너 막힘 가설을 배제한 사례', { exact: true }).click()
  await expect(publicResults.getByRole('link', { name: /MAIB 공식 보고서 검색 열기/ })).toHaveAttribute('href', 'https://www.gov.uk/maib-reports')
  await expect(publicResults.getByRole('button', { name: '제한 확인 후 채택' })).toHaveCount(0)
  await publicResults.getByRole('button', { name: '공개 참고자료 전체 5건 보기' }).click()
  await expect(publicResults).toContainText('MAIB Safety Digest 3/1995')
  await expect(publicResults).toContainText('PERKO 0594')
  await expect(publicResults).toContainText('GROCO · 932 Series Duplex')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)

  await search('MAIB')
  await expect(page.getByRole('region', { name: '검색 결과' })).toContainText('가상 검증자료 0건')
  await expect(publicResults.getByRole('heading')).toHaveText('공개 참고자료 · 3건')
  await search('MAIB 3/1995')
  await expect(publicResults.getByRole('heading')).toHaveText('공개 참고자료 · 1건')
  await expect(publicResults).toContainText('MAIB Safety Digest 3/1995')
  await search('GROCO')
  await expect(publicResults.getByRole('heading')).toHaveText('공개 참고자료 · 1건')
  await expect(publicResults).toContainText('GROCO · 932 Series Duplex')
})

test('발표용 화면에서도 위험 입력을 보류하고 종료한 세션은 폐기한다', async ({ page }) => {
  await page.goto('/')
  await startReport(page)
  await page.getByLabel('이상 현상', { exact: true }).fill('스트레이너 근처 화재')
  await page.getByRole('button', { name: '근거 찾기' }).click()
  await expect(page.getByRole('heading', { name: '보고 작성을 보류했습니다' })).toBeVisible()
  await expect(page.getByRole('region', { name: '책임자에게 전달할 메모' })).toContainText('스트레이너 근처 화재')
  await expect(page.getByRole('heading', { name: '근거 후보' })).toHaveCount(0)
  const end = page.waitForRequest(request => request.url().endsWith('/sessions/end'))
  await page.getByRole('button', { name: '종료하고 입력 폐기' }).click()
  await expect(page.getByText('세션을 종료하고 입력을 폐기했습니다.')).toBeVisible()
  const oldSession = (await end).postDataJSON().session_id
  const ended = await page.request.post('/api/report-v1/session-operations', { data: {
    contract_version: 'report-v1', request_id: 'closed-presentation-session', operation: 'sync_session_state', session_id: oldSession,
  } })
  expect(ended.status()).toBe(410)
  await openSample(page)
  for (const button of await page.getByRole('button', { name: '이 항목은 모름' }).all()) await button.click()
  await page.getByRole('button', { name: '답변하고 근거 찾기' }).click()
  await expect(page.getByRole('heading', { name: '근거 후보' })).toBeVisible()
  await page.getByRole('article', { name: measurementCard }).getByRole('button', { name: '폐기' }).click()
  await page.getByRole('button', { name: '보고 초안 만들기' }).click()
  await expect(page.getByRole('region', { name: '보고 내용' })).toContainText('모름')
  await expect(page.getByRole('region', { name: '채택한 참고자료' })).toContainText('채택한 자료 없음')
})
