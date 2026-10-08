import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { InterpretationPanel } from './InterpretationPanel'
import { Observation } from '../situation/SituationWorkspace'
import type { Snapshot } from '../api/contracts'
import { draftValue, harness, interpretation, source } from './fixtures.test-helper'

describe('8-4 확인 화면', () => {
  it('확인한 초기 관찰은 현재 참조의 미확인·확인 불가를 구분한다', () => {
    const o = { observation_id: 'observation-1', field_key: 'alarm_state', quality_state: 'unknown', value: null }
    const snapshot: Snapshot = { intake: null, observations: [o], current_observation_ids: { alarm_state: 'observation-1' }, followups: [], summary: null,
      knowledge_query: null, matches: [], selections: [], report_draft: null, resolution_refs: { 'observation-1': 'unavailable' } }
    const view = render(<dl><Observation observation={o} snapshot={snapshot} /></dl>)
    expect(screen.getByText('현재 확인 불가')).toBeInTheDocument()
    view.rerender(<dl><Observation observation={o} snapshot={{ ...snapshot, resolution_refs: { 'observation-1': 'unknown' } }} /></dl>)
    expect(screen.queryByText('현재 확인 불가')).not.toBeInTheDocument()
  })
  it('원문 근거·규칙 보완·미반영과 개별 검토를 표시한다', async () => {
    const user = userEvent.setup(), { adapter, bodies } = harness()
    await adapter.start('situation')
    render(<InterpretationPanel adapter={adapter} target="situation_intake" snapshot={null} />)
    await user.click(screen.getByRole('button', { name: '해석 초안 사용' }))
    await user.type(screen.getByLabelText('해석할 원문'), source)
    await user.selectOptions(screen.getByLabelText('해석 현장 안전 확인'), 'clear')
    await user.selectOptions(screen.getByLabelText('해석 즉각 위험 우려'), 'no')
    await user.click(screen.getByRole('button', { name: '원문 해석 요청' }))
    expect(await screen.findByText(/업무 미반영 · 후보 1개/)).toBeInTheDocument()
    expect(screen.getByText('모델 누락을 원문 규칙으로 보완')).toBeInTheDocument()
    expect(screen.getByLabelText('후보 1 검토')).toHaveValue('')
    expect(screen.getByLabelText('관찰한 내용')).toHaveValue(source)
    expect(screen.getByLabelText('관찰한 내용')).toHaveAttribute('readonly')
    await user.click(screen.getByText('원문에서 근거 위치 확인'))
    expect(document.querySelector('mark')?.textContent).toBe(source)
    await user.selectOptions(screen.getByLabelText('관찰자 역할'), '초급 기관사')
    await user.type(screen.getByLabelText('장비 표현'), '해수 스트레이너')
    await user.selectOptions(screen.getByLabelText('장비 운전 상태'), 'running')
    await user.selectOptions(screen.getByLabelText('관찰 시각 정확도'), 'unknown')
    await user.selectOptions(screen.getByLabelText('현장 안전 확인', { exact: true }), 'clear')
    await user.selectOptions(screen.getByLabelText('즉각 위험 우려', { exact: true }), 'no')
    await user.click(screen.getByRole('button', { name: '확인한 내용으로 상황 적용' }))
    expect(screen.getByText(/모든 후보에서/)).toBeInTheDocument()
    expect(bodies.some(b => JSON.parse(b).operation === 'apply_interpretation')).toBe(false)
  })
  it('모델 미설정 실패는 수동 복귀하고 원문을 복원하지 않는다', async () => {
    const user = userEvent.setup(), { adapter } = harness(async req => ({ status: 200, response: interpretation(req, req.operation === 'request_interpretation' ? {
      status: 'unavailable', draft: { ...draftValue(), status: 'unavailable', raw_text: undefined, candidates: [], warnings: ['MODEL_NOT_CONFIGURED'] },
    } : {}) }))
    await adapter.start('situation')
    render(<InterpretationPanel adapter={adapter} target="situation_intake" snapshot={null} />)
    await user.click(screen.getByRole('button', { name: '해석 초안 사용' }))
    await user.type(screen.getByLabelText('해석할 원문'), source)
    await user.selectOptions(screen.getByLabelText('해석 현장 안전 확인'), 'unknown')
    await user.selectOptions(screen.getByLabelText('해석 즉각 위험 우려'), 'no')
    await user.click(screen.getByRole('button', { name: '원문 해석 요청' }))
    expect(await screen.findByText(/현재 로컬 해석 모델이 설정되지/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '초안 폐기·수동 입력으로' }))
    await waitFor(() => expect(screen.getByRole('button', { name: '해석 초안 사용' })).toBeInTheDocument())
    expect(screen.queryByText(source)).not.toBeInTheDocument()
    expect(adapter.canOperate()).toBe(true)
  })
})
