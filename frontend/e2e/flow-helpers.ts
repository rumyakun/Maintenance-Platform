import { expect, type Page } from '@playwright/test'

export async function confirmed(page: Page) {
  await page.goto('/legacy.html')
  await page.getByRole('button', { name: /상황 정리 시작/ }).click()
  await page.getByLabel('관찰한 내용', { exact: true }).fill('가상 기록: 해수 냉각 스트레이너 차압 표시 변화')
  await page.getByLabel('관찰자 역할', { exact: true }).selectOption('초급 기관사')
  await page.getByLabel('장비 표현', { exact: true }).fill('해수 냉각 스트레이너')
  await page.getByLabel('장비 운전 상태', { exact: true }).selectOption('running')
  await page.getByLabel('관찰 시각 정확도', { exact: true }).selectOption('unknown')
  await page.getByLabel('현장 안전 확인', { exact: true }).selectOption('clear')
  await page.getByLabel('즉각 위험 우려', { exact: true }).selectOption('no')
  await page.getByRole('button', { name: '상황 제출', exact: true }).click()
  await expect(page.getByRole('heading', { name: '추가 정보 확인' })).toBeVisible()
  const states = page.getByLabel(/답변 상태$/)
  for (let i = 0; i < await states.count(); i++) await states.nth(i).selectOption('unknown')
  await page.getByLabel('변화 양상 답변 상태', { exact: true }).selectOption('answered')
  await page.getByLabel('변화 양상 정보 구분', { exact: true }).selectOption('estimated')
  await page.getByLabel('변화 양상 답변', { exact: true }).fill('가상 추정: 이전 기록과 비교 필요')
  await page.getByRole('button', { name: '선택한 답변 제출' }).click()
  await page.getByRole('button', { name: '요약 준비', exact: true }).click()
  await page.getByRole('button', { name: '요약 확인', exact: true }).click()
  await expect(page.getByRole('button', { name: '상황 기반 지식 검색', exact: true })).toBeEnabled()
}
export async function search(page: Page, terms = '차압', category = 'fault_knowledge') {
  await page.getByLabel('찾을 정보 종류', { exact: true }).selectOption(category)
  await page.getByLabel('검색에 사용할 단어', { exact: true }).fill(terms)
  await page.getByRole('button', { name: '가상 자료 검색', exact: true }).click()
  await expect(page.getByRole('heading', { name: '검색 결과', exact: true })).toBeVisible()
}
export async function select(page: Page) {
  await page.getByRole('button', { name: '근거 상세 보기', exact: true }).click()
  await expect(page.getByRole('heading', { name: '근거 상세', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: '보고 초안에 가상 자료 선택', exact: true })).toBeDisabled()
  await page.getByLabel('적용 제한을 읽었으며 가상 검증자료임을 확인했습니다.', { exact: true }).check()
  await page.getByRole('button', { name: '보고 초안에 가상 자료 선택', exact: true }).click()
  await expect(page.getByText('이 가상 자료를 초안의 검증자료 구역에 선택했습니다.', { exact: true })).toBeVisible()
}
export async function report(page: Page) {
  await page.getByRole('button', { name: '보고 초안 생성', exact: true }).click()
  await expect(page.getByRole('heading', { name: '보고 초안', exact: true })).toBeVisible()
}

