import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ReportApp } from '../report/ReportApp'
import { PublicReferences } from './PublicReferences'
import { createPresentationRecord, presentationQuestion } from './scenario'
import '../styles.css'

const root = createRoot(document.getElementById('root')!)

async function render() {
  try {
    const response = await fetch('/healthz')
    if (!response.ok) throw new Error('Presentation server unavailable')
    const { mode, llm } = await response.json()
    if (mode !== 'presentation' || (llm !== 'simulated' && llm !== 'live')) throw new Error('Unexpected server mode')
    root.render(<StrictMode><ReportApp presentation={{
      createRecord: createPresentationRecord, question: presentationQuestion, simulated: llm === 'simulated',
      renderPublicReferences: conditions => <PublicReferences conditions={conditions} />,
    }} /></StrictMode>)
  } catch {
    root.render(<main role="alert"><h1>발표용 데모에 연결할 수 없습니다</h1><p>Start-Presentation-Demo.cmd 실행 창에 표시된 주소를 열어 주세요.</p></main>)
  }
}

void render()
