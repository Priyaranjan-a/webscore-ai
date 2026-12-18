import { lazy, Suspense } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { Navbar } from './components/Navbar';
import { Footer } from './components/Footer';
import { useTheme } from './hooks/useTheme';

// Lazy-loaded routes for optimal code splitting
const LandingPage = lazy(() =>
  import('./pages/LandingPage').then((m) => ({ default: m.LandingPage }))
);
const ScanningPage = lazy(() =>
  import('./pages/ScanningPage').then((m) => ({ default: m.ScanningPage }))
);
const ResultsDashboard = lazy(() =>
  import('./dashboard/ResultsDashboard').then((m) => ({ default: m.ResultsDashboard }))
);
const HistoryPage = lazy(() =>
  import('./pages/HistoryPage').then((m) => ({ default: m.HistoryPage }))
);

function RouteFallback() {
  return (
    <div className="min-h-[60vh] flex items-center justify-center">
      <Loader2 className="w-7 h-7 animate-spin text-indigo-500" />
    </div>
  );
}

export function App() {
  const { theme, toggle } = useTheme();

  return (
    <BrowserRouter>
      <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 dark:bg-navy-950 dark:text-slate-100 transition-colors">
        <Navbar theme={theme} onToggleTheme={toggle} />
        <main className="flex-1">
          <Suspense fallback={<RouteFallback />}>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/scan/:scanId" element={<ScanningPage />} />
              <Route path="/results/:scanId" element={<ResultsDashboard />} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="*" element={<LandingPage />} />
            </Routes>
          </Suspense>
        </main>
        <Footer />
      </div>
    </BrowserRouter>
  );
}

export default App;
