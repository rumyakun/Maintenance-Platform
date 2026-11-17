import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { LegacyApp } from './App'
import { ReportApp } from './report/ReportApp'
import './styles.css'

// Explicit historical regression entry; never an API-failure fallback.
const historicalReport = new URLSearchParams(window.location.search).has('report')
createRoot(document.getElementById('root')!).render(<StrictMode>{historicalReport ? <ReportApp /> : <LegacyApp />}</StrictMode>)
