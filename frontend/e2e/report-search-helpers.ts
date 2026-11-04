import { expect, type Page } from '@playwright/test'

export const reviewLabel = '현재 초안의 정보 성격·미확인 사항·자료 제한을 검토했습니다.'
export async function reportReady(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: '상황보고 작성 시작', exact: true }).click()
  await page.getByLabel('현장 위험 징후', { exact: true }).selectOption('clear')
  await page.getByLabel('즉각 위험 우려', { exact: true }).selectOption('no')
  await page.getByLabel('작성 역할', { exact: true }).fill('당직 기관사')
  await page.getByLabel('일반 장비 표현', { exact: true }).fill('해수 냉각 스트레이너')
  await page.getByLabel('관찰 설명 원문', { exact: true }).fill('가상 보고 기록: 표시 변화')
  await page.getByLabel('설명 내용 정보 성격', { exact: true }).selectOption('estimated')
  await page.getByLabel('관찰 시각 상태·정확도', { exact: true }).selectOption('unavailable')
  for (const label of ['장비 운전 상태', '관찰 현상', '처음 확인한 시점', '변화 추세', '운전 조건', '최근 변경·작업', '계측 기록 여부', '경보 여부', '책임자 보고 상태', '기수행 조치 여부']) await page.getByLabel(`${label} 답변 상태`, { exact: true }).selectOption('unknown')
  await page.getByRole('button', { name: '기록하고 누락 항목 확인', exact: true }).click()
  await page.getByRole('button', { name: '상황 요약 검토', exact: true }).click()
  await page.getByRole('button', { name: '현재 요약 확인', exact: true }).click()
}
export async function searchReady(page: Page) {
  await reportReady(page)
  await page.getByRole('button', { name: '참고자료 찾아보기', exact: true }).click()
}
export async function source(page: Page, question = '가상 질문: 관찰·고장 관련 차압 자료') {
  await page.getByLabel('찾고 싶은 내용', { exact: true }).fill(question)
  await safety(page)
}
export async function safety(page: Page) {
  await page.getByLabel('검색 현장 위험 징후', { exact: true }).selectOption('clear')
  await page.getByLabel('검색 즉각 위험 우려', { exact: true }).selectOption('no')
}
export async function search(page: Page, term = '차압') {
  await source(page)
  await page.getByLabel('찾을 정보 종류', { exact: true }).selectOption('fault_knowledge')
  await page.getByLabel('검색에 사용할 단어', { exact: true }).fill(term)
  await page.getByRole('button', { name: '가상 자료 검색', exact: true }).click()
  await expect(page.getByRole('region', { name: '현재 검색 결과', exact: true })).toBeVisible()
}
export async function select(page: Page) {
  await page.getByText('자료 상세·출처와 제한 확인', { exact: true }).click()
  await page.getByLabel('적용 제한을 읽었으며 가상 검증자료임을 확인했습니다.', { exact: true }).check()
  await page.getByRole('button', { name: '보고 초안에 가상 자료 선택', exact: true }).click()
  await expect(page.getByText('현재 요약에 연결해 선택했습니다. 실제 근거는 아닙니다.', { exact: true })).toBeVisible()
}
