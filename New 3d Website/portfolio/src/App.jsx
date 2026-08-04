import React, { Suspense, useState, useEffect } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import RetroDesktop from './scenes/RetroDesktop'
import MobileHome from './pages/MobileHome'

// Detect if device can handle 3D (rough heuristic)
function useCanHandle3D() {
  const [can3D, setCan3D] = useState(true)
  useEffect(() => {
    // Mobile devices or low-end: serve the flat mobile-friendly page
    const isMobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)
    const isLowEnd = navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2
    if (isMobile || isLowEnd) setCan3D(false)
  }, [])
  return can3D
}

function App() {
  const can3D = useCanHandle3D()

  return (
    <BrowserRouter>
      <Routes>
        {/* Mobile-friendly version always accessible at /m */}
        <Route path="/m" element={<MobileHome />} />
        {/* Main route: 3D if capable, mobile if not */}
        <Route
          path="/*"
          element={can3D ? <RetroDesktop /> : <MobileHome />}
        />
      </Routes>
    </BrowserRouter>
  )
}

export default App
