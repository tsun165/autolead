import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import AuthGate from './Login.jsx'
import WakeNotice from './WakeNotice.jsx'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <WakeNotice />
    <AuthGate>
      <App />
    </AuthGate>
  </React.StrictMode>,
)
