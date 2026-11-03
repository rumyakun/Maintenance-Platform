import { expect, test } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { basename, dirname, resolve } from 'node:path'
import { tmpdir } from 'node:os'
import { search } from './flow-helpers'

test('SQLite 전용: 카탈로그 변조의 실제 500은 이전 카드나 0건으로 대체되지 않는다', async ({ page }) => {
  const catalog = process.env.MAINTENANCE_E2E_CATALOG_DB
  test.skip(!catalog, '새 임시 가상 카탈로그를 만드는 test:e2e:sqlite에서만 실행')
  // Never mutate an existing developer catalog: accept only the runner's private temp file.
  if (!catalog || basename(catalog) !== 'synthetic.sqlite3' ||
      dirname(dirname(resolve(catalog))) !== resolve(tmpdir()) ||
      !basename(dirname(catalog)).startsWith('maintenance-platform-e2e-')) throw new Error('Unexpected test catalog')
  await page.goto('/legacy.html')
  await page.getByRole('button', { name: /지식 찾기 시작/ }).click()
  await page.getByLabel('찾고 싶은 내용', { exact: true }).fill('가상 차압 관찰 기록')
  await search(page)
  await expect(page.getByText('가상 검증자료 1건', { exact: true })).toBeVisible()
  const python = resolve('../backend', process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python')
  execFileSync(python, ['-c',
    "import sqlite3, sys; connection = sqlite3.connect(sys.argv[1]); connection.execute(\"UPDATE synthetic_knowledge SET title='unapproved-synthetic-marker'\"); connection.commit(); connection.close()",
    catalog])
  const failure = page.waitForResponse(response => response.url().endsWith('/session-operations') && response.status() === 500)
  await page.getByRole('button', { name: '현재 상태 확인', exact: true }).click()
  const failed = await failure
  expect((await failed.json()).error.code).toBe('TEMPORARY_PROCESSING_FAILURE')
  await expect(page.getByText(/서버가 요청을 완료하지 못했습니다/)).toBeVisible()
  await expect(page.getByRole('heading', { name: '검색 결과', exact: true })).toHaveCount(0)
  await expect(page.getByText('가상 검증자료 0건', { exact: true })).toHaveCount(0)
  await expect(page.locator('body')).not.toContainText('unapproved-synthetic-marker')
  await page.getByRole('button', { name: '같은 요청 다시 보내기', exact: true }).click()
  await expect(page.getByRole('heading', { name: '검색 결과', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: '세션 종료', exact: true }).click()
  await expect(page.getByText(/서버 세션을 종료했습니다/)).toBeVisible()
})
