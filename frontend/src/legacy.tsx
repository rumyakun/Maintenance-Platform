import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { LegacyApp } from './App'
import './styles.css'

// Explicit historical regression entry; never an API-failure fallback.
createRoot(document.getElementById('root')!).render(<StrictMode><LegacyApp /></StrictMode>)
