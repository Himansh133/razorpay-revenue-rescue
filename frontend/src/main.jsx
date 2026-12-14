import "@fontsource-variable/dm-sans"
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { lazy, Suspense } from 'react'
import Landing from './pages/Landing.jsx'

const Dashboard = lazy(() => import('./App.jsx'))

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Suspense fallback={<p>Loading dashboard…</p>}>
      {['/dashboard', '/operator'].includes(window.location.pathname.replace(/\/$/, '')) ? <Dashboard /> : <Landing />}
    </Suspense>
  </StrictMode>,
)
