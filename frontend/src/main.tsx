import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { GuidedReportApp } from './report/GuidedReportApp'
import './styles.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <GuidedReportApp />
  </StrictMode>,
)
