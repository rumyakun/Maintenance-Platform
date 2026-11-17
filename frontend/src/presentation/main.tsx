import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { GuidedReportApp } from '../report/GuidedReportApp'
import { PublicReferences } from './PublicReferences'
import '../styles.css'

const root = createRoot(document.getElementById('root')!)
const sampleObservation = '약 20분 전 해수 냉각 스트레이너의 차압계 표시가 오르내렸습니다.'

async function render() {
  try {
    const response = await fetch('/healthz')
    if (!response.ok) throw new Error('Presentation server unavailable')
    const { mode, llm } = await response.json()
    if (mode !== 'presentation' || (llm !== 'simulated' && llm !== 'live')) throw new Error('Unexpected server mode')
    root.render(<StrictMode><GuidedReportApp presentation={{
      sampleObservation, simulated: llm === 'simulated',
      renderPublicReferences: query => <PublicReferences key={query} query={query} />,
    }} /></StrictMode>)
  } catch {
    root.render(<main role="alert"><h1>발표용 데모에 연결할 수 없습니다</h1><p>Start-Presentation-Demo.cmd 실행 창에 표시된 주소를 열어 주세요.</p></main>)
  }
}

void render()
