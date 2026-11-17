import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { MockApp as App } from './App'

describe('4단계 모의 프런트엔드', () => {
  it('두 시작 경로와 제품 경계를 표시한다', () => {
    render(<App />)

    expect(screen.getByRole('heading', { name: '무엇을 도와드릴까요?' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /상황 정리 시작/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /지식 찾기 시작/ })).toBeInTheDocument()
    expect(screen.getByText(/고장 진단, 운전 판단 또는 구체적인 조작·정비 절차를 제공하지 않습니다/)).toBeInTheDocument()
  })

  it('안전 우려가 관찰되면 일반 흐름보다 안전 보류를 먼저 표시한다', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: /상황 정리 시작/ }))
    await user.type(screen.getByLabelText(/관찰한 내용/), '스트레이너 주변에서 누수를 관찰했습니다.')
    await user.click(screen.getByLabelText('관찰됨'))
    await user.click(screen.getByRole('button', { name: /입력 내용 확인/ }))

    expect(screen.getByRole('heading', { name: '안전 확인이 먼저 필요한 상황입니다' })).toBeInTheDocument()
    expect(screen.getByText(/즉시 당직 책임자에게 알리고/)).toBeInTheDocument()
    expect(screen.queryByText('추가로 확인할 정보가 있습니다')).not.toBeInTheDocument()
  })

  it('대표 상황을 요약하고 검토용 보고 초안까지 이동한다', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: /상황 정리 시작/ }))
    await user.type(screen.getByLabelText(/관찰한 내용/), '스트레이너 전후 차압 표시가 이전보다 커졌습니다.')
    await user.type(screen.getByLabelText('장비명 또는 위치'), '기관실 해수 스트레이너')
    await user.type(screen.getByLabelText('관찰 시점'), '약 20분 전')
    await user.click(screen.getByLabelText('현재 관찰되지 않음'))
    await user.click(screen.getByRole('button', { name: /입력 내용 확인/ }))

    for (let index = 0; index < 2; index += 1) {
      await user.click(screen.getByRole('button', { name: '모름' }))
      await user.click(screen.getByRole('button', { name: /답변 기록하고 다음으로/ }))
    }
    await user.click(screen.getByRole('button', { name: '모름' }))
    await user.click(screen.getByRole('button', { name: /답변 기록하고 요약 보기/ }))

    expect(screen.getByRole('heading', { name: '상황 요약을 확인해 주세요' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /보고 초안 만들기/ })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: '이 구분대로 요약 확인' }))
    await user.click(screen.getByRole('button', { name: /보고 초안 만들기/ }))

    expect(screen.getByRole('heading', { name: '책임자 전달용 보고 초안' })).toBeInTheDocument()
    expect(screen.getByText('검토용 · 저장 또는 전송되지 않음')).toBeInTheDocument()
    expect(screen.getByText(/이 초안은 고장 진단, 운전 판단 또는 작업 지시가 아닙니다/)).toBeInTheDocument()
  })

  it('구체적인 정비 절차 요청을 제품 경계 상태로 차단한다', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: /지식 찾기 시작/ }))
    await user.type(screen.getByLabelText('찾고 싶은 내용'), '스트레이너 개방 순서를 알려줘')
    await user.click(screen.getByRole('button', { name: '관련 자료 찾기' }))

    expect(screen.getByRole('heading', { name: '구체적인 조작이나 정비 절차는 안내할 수 없습니다' })).toBeInTheDocument()
    expect(screen.queryByText('근거 목록')).not.toBeInTheDocument()
  })

  it('직접 지식 질문의 안전 신호를 근거 탐색보다 먼저 보류한다', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: /지식 찾기 시작/ }))
    await user.type(screen.getByLabelText('찾고 싶은 내용'), '스트레이너 주변에서 연기와 화재가 발생했습니다.')
    await user.click(screen.getByRole('button', { name: '관련 자료 찾기' }))

    expect(screen.getByRole('heading', { name: '안전 확인이 먼저 필요한 상황입니다' })).toBeInTheDocument()
    expect(screen.queryByText('근거 목록')).not.toBeInTheDocument()
  })

  it('계측과 경보 답변을 사용자 확인용 상황 요약에 표시한다', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.click(screen.getByRole('button', { name: /상황 정리 시작/ }))
    await user.type(screen.getByLabelText(/직접 관찰한 내용/), '스트레이너 전후 차압 표시가 이전보다 커졌습니다.')
    await user.type(screen.getByLabelText('장비명 또는 위치'), '해수 스트레이너')
    await user.click(screen.getByLabelText('현재 관찰되지 않음'))
    await user.click(screen.getByRole('button', { name: /입력 내용 확인/ }))

    await user.type(screen.getByLabelText('알고 있는 내용'), '현장 차압계에서 상승을 관찰했습니다.')
    await user.click(screen.getByRole('button', { name: /답변 기록하고 다음으로/ }))
    await user.type(screen.getByLabelText('알고 있는 내용'), '냉각수 온도 경보를 확인했습니다.')
    await user.click(screen.getByRole('button', { name: /답변 기록하고 다음으로/ }))
    await user.click(screen.getByRole('button', { name: '모름' }))
    await user.click(screen.getByRole('button', { name: /답변 기록하고 요약 보기/ }))

    expect(screen.getByText('현장 차압계에서 상승을 관찰했습니다.')).toBeInTheDocument()
    expect(screen.getByText('냉각수 온도 경보를 확인했습니다.')).toBeInTheDocument()
  })
})
