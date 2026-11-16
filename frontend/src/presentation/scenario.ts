import type { Answer, FactField, Quality, TimeAnswer } from '../report/contracts'
import { makeFact, type FactDraft, type RecordDraft } from '../report/model'

const observation = '당직 순찰 중 해수 냉각 스트레이너의 차압 표시가 흔들리는 것을 봤습니다.'
export const presentationQuestion = '관찰·고장 관련 차압 자료를 찾고 싶습니다.'

const answered = (value: string): Answer => ({ resolution: 'answered', value })
const unresolved = { resolution: 'unknown' } as const
const exact = (timestamp: string): TimeAnswer => ({ resolution: 'answered', value: { time_kind: 'exact', timestamp } })

function fact(field: FactField, value: string, quality: Quality = 'observed'): FactDraft {
  return { ...makeFact(field), content: answered(value), quality_state: quality }
}

export function createPresentationRecord(): RecordDraft {
  const observationTime = exact('2026-11-16T09:20:00+09:00')
  return {
    observer_role: '당직 기관사',
    equipment_context: {
      system_scope: 'sea_water_cooling', equipment_type: 'strainer', functional_label: '해수 냉각 스트레이너',
      functional_location: '기관실 해수 냉각계통', operating_state: answered('running'),
    },
    original_description: observation,
    observation_time: observationTime,
    safety: { safety_concern: 'clear', immediate_risk_concern: false },
    alarm_status: answered('none'),
    reporting_status: answered('not_reported'),
    action_status: answered('none'),
    measurement_status: answered('recorded'),
    entries: [
      fact('description', observation),
      fact('phenomenon', '차압계 표시가 잠시 오르내렸습니다.'),
      fact('onset_time', '09시 20분 순찰 중 처음 확인했습니다.'),
      fact('trend', '관찰 중 표시가 여러 차례 오르내렸습니다.'),
      fact('operating_context', '확인 당시 해수 냉각 펌프가 운전 중이었습니다.'),
      makeFact('recent_change'),
      {
        ...fact('environment', '교대 때 해수에 부유물이 보였다고 전달받았습니다.', 'received'),
        received: { role: answered('이전 당직 기관사'), time: exact('2026-11-16T09:00:00+09:00') },
      },
      fact('related_observation', '해수 상태와 관련이 있을 가능성을 생각했습니다.', 'estimated'),
      {
        ...fact('measurement', '관찰 중 한 시점에 차압계에 12 kPa가 표시됐습니다.'),
        numeric_text: '12',
        measurement: {
          unit: answered('kPa'), measurement_point: answered('스트레이너 입구와 출구 사이'),
          instrument_source: answered('현장 차압계'), time: observationTime,
        },
        comparison: { baseline: unresolved, time: unresolved },
      },
    ],
  }
}
