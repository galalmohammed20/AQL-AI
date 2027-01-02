import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

// The dev origin remains worker-free (HMR and tests are unaffected).
if (import.meta.env.PROD && 'serviceWorker' in navigator && window.isSecureContext) {
  window.addEventListener('load', () => {
    void navigator.serviceWorker.register('/aql-sw.js', {scope:'/'}).catch(() => {
      // The ordinary web app remains usable when service workers are unavailable.
    })
  }, {once:true})
}
