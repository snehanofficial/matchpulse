import { Routes, Route, Navigate } from 'react-router'
import { AppShell } from '../components/layout/AppShell'
import { OverviewPage } from '../pages/OverviewPage'
import { AnalyzePage } from '../pages/AnalyzePage'
import { JobProgressPage } from '../pages/JobProgressPage'
import { ResultsPage } from '../pages/ResultsPage'
import { CalibrationPage } from '../pages/CalibrationPage'
import { SettingsPage } from '../pages/SettingsPage'

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/analyze" element={<AnalyzePage />} />
        <Route path="/jobs/:jobId" element={<JobProgressPage />} />
        <Route path="/results" element={<ResultsPage />} />
        <Route path="/results/:jobId" element={<ResultsPage />} />
        <Route path="/calibration" element={<CalibrationPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
