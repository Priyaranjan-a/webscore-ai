import { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Activity,
  CheckCircle2,
  Clock,
  Cpu,
  Moon,
  Sun,
  AlertCircle,
  Sparkles,
} from 'lucide-react';
import { fetchEngineStatus } from '../services/api';
import type { EngineStatus } from '../types/webscore';

interface NavbarProps {
  theme: 'dark' | 'light';
  onToggleTheme: () => void;
}

export function Navbar({ theme, onToggleTheme }: NavbarProps) {
  const location = useLocation();
  const [status, setStatus] = useState<EngineStatus | null>(null);
  const [openStatus, setOpenStatus] = useState(false);

  useEffect(() => {
    fetchEngineStatus().then(setStatus).catch(() => setStatus(null));
  }, []);

  const navLink = (to: string, label: string) => {
    const active = location.pathname === to;
    return (
      <Link
        to={to}
        className={`text-sm font-medium transition-colors px-3 py-1.5 rounded-lg ${
          active
            ? 'text-indigo-600 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-500/10'
            : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
        }`}
      >
        {label}
      </Link>
    );
  };

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/80 dark:border-slate-800/70 bg-white/80 dark:bg-navy-950/80 backdrop-blur-xl">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <Link to="/" className="flex items-center gap-2.5 group">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 via-violet-500 to-blue-500 flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <Sparkles className="w-5 h-5 text-white" />
          </div>
          <div className="leading-tight">
            <div className="font-bold tracking-tight text-slate-900 dark:text-white text-base">
              WebScore <span className="text-indigo-500 dark:text-indigo-400">AI</span>
            </div>
            <div className="text-[10px] font-medium tracking-wider uppercase text-slate-500 dark:text-slate-400">
              Analyze. Score. Improve.
            </div>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-1">
          {navLink('/', 'Home')}
          {location.pathname === '/' && (
            <>
              <a
                href="#features"
                className="text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white px-3 py-1.5"
              >
                Features
              </a>
              <a
                href="#how-it-works"
                className="text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white px-3 py-1.5"
              >
                How It Works
              </a>
              <a
                href="#faq"
                className="text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white px-3 py-1.5"
              >
                FAQ
              </a>
            </>
          )}
          {navLink('/history', 'Scan History')}
        </nav>

        <div className="flex items-center gap-2 relative">
          <Link
            to="/history"
            className="md:hidden p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="Scan History"
          >
            <Clock className="w-4 h-4" />
          </Link>

          <button
            onClick={() => setOpenStatus((v) => !v)}
            className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-navy-900 text-slate-600 dark:text-slate-300 hover:border-indigo-400/50 transition-colors"
            title="Analysis Engine Status"
          >
            <Cpu className="w-3.5 h-3.5 text-indigo-500" />
            <span className="hidden sm:inline">Engines</span>
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                status ? (status.openai_configured ? 'bg-emerald-500' : 'bg-amber-400') : 'bg-slate-400'
              }`}
            />
          </button>

          {openStatus && (
            <div
              className="absolute right-0 top-12 w-80 ws-surface p-4 z-50 text-xs"
              onMouseLeave={() => setOpenStatus(false)}
            >
              <div className="flex items-center justify-between mb-3 pb-2 border-b border-slate-200 dark:border-slate-800">
                <span className="font-semibold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
                  <Activity className="w-4 h-4 text-indigo-500" /> Engine Configuration
                </span>
                <button
                  onClick={() => setOpenStatus(false)}
                  className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                >
                  Close
                </button>
              </div>
              {status ? (
                <ul className="space-y-2.5">
                  <StatusRow
                    label="Playwright Browser"
                    ok={true}
                    value={status.playwright_browser}
                  />
                  <StatusRow
                    label="axe-core Accessibility"
                    ok={status.axe_core_bundled}
                    value={status.axe_core_bundled ? 'Bundled (local)' : 'Missing'}
                  />
                  <StatusRow
                    label="Database"
                    ok={true}
                    value={status.database_type}
                  />
                  <StatusRow
                    label="OpenAI Vision & AI"
                    ok={status.openai_configured}
                    value={status.openai_configured ? status.openai_vision_model : 'Not configured (.env)'}
                  />
                  <StatusRow
                    label="PageSpeed Insights Key"
                    ok={status.pagespeed_key_configured}
                    value={status.pagespeed_key_configured ? 'Configured' : 'Public quota / lab fallback'}
                  />
                  <StatusRow
                    label="Lighthouse CLI"
                    ok={status.lighthouse_cli_available}
                    value={status.lighthouse_cli_available ? 'Installed' : 'Not installed'}
                  />
                </ul>
              ) : (
                <p className="text-slate-500 dark:text-slate-400">
                  Backend engine status unavailable. Ensure the FastAPI server is running on port 8000.
                </p>
              )}
            </div>
          )}

          <button
            onClick={onToggleTheme}
            aria-label="Toggle light/dark theme"
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-navy-900 text-slate-600 dark:text-slate-300 hover:text-indigo-500 dark:hover:text-indigo-400 transition-colors"
          >
            {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </div>
    </header>
  );
}

function StatusRow({ label, ok, value }: { label: string; ok: boolean; value: string }) {
  return (
    <li className="flex items-start justify-between gap-2">
      <span className="text-slate-500 dark:text-slate-400">{label}</span>
      <span className="inline-flex items-center gap-1 font-medium text-right text-slate-800 dark:text-slate-200">
        {ok ? (
          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
        ) : (
          <AlertCircle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
        )}
        <span className="truncate max-w-[140px]" title={value}>
          {value}
        </span>
      </span>
    </li>
  );
}
