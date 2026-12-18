import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Circle,
  Loader2,
  XCircle,
  Globe,
} from 'lucide-react';
import { fetchScanStatus, getWebSocketUrl } from '../services/api';
import type { ScanStatusResponse, ScanStep } from '../types/webscore';

export function ScanningPage() {
  const { scanId } = useParams<{ scanId: string }>();
  const navigate = useNavigate();
  const [status, setStatus] = useState<ScanStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const navigatedRef = useRef(false);

  useEffect(() => {
    if (!scanId) return;
    let active = true;
    let ws: WebSocket | null = null;
    let pollTimer: number | null = null;

    const applyStatus = (data: ScanStatusResponse) => {
      if (!active) return;
      setStatus(data);
      if (data.status === 'completed' && !navigatedRef.current) {
        navigatedRef.current = true;
        window.setTimeout(() => navigate(`/results/${scanId}`, { replace: true }), 650);
      }
      if (data.status === 'failed') {
        setError(data.error_message || 'The website scan failed.');
      }
    };

    const poll = async () => {
      try {
        const data = await fetchScanStatus(scanId);
        applyStatus(data);
        if (data.status === 'completed' || data.status === 'failed') {
          if (pollTimer) window.clearInterval(pollTimer);
        }
      } catch (err: any) {
        if (active) setError(err?.message || 'Unable to fetch scan status.');
      }
    };

    // Initial fetch + polling fallback every 1.8s
    poll();
    pollTimer = window.setInterval(poll, 1800);

    // WebSocket for instant step updates
    try {
      ws = new WebSocket(getWebSocketUrl(scanId));
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg && msg.scan_id) applyStatus(msg);
        } catch {
          // ignore ping / parse errors
        }
      };
      ws.onerror = () => {
        // Polling fallback handles updates seamlessly
      };
    } catch {
      // ignore WS failure; polling continues
    }

    return () => {
      active = false;
      if (pollTimer) window.clearInterval(pollTimer);
      if (ws && ws.readyState < 2) ws.close();
    };
  }, [scanId, navigate]);

  const steps: ScanStep[] = status?.steps || [];
  const progress = status?.progress ?? 0;

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-14">
      <Link
        to="/"
        className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-indigo-500 dark:text-slate-400 dark:hover:text-indigo-400 mb-6"
      >
        <ArrowLeft className="w-4 h-4" /> Back to Scanner
      </Link>

      <div className="ws-surface p-6 sm:p-8">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
          <div className="min-w-0">
            <div className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-600 dark:text-indigo-400 mb-1">
              {status?.status === 'failed' ? (
                <XCircle className="w-3.5 h-3.5 text-rose-500" />
              ) : (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              )}
              <span className="uppercase tracking-wider">
                {status?.status === 'failed'
                  ? 'Scan Failed'
                  : status?.status === 'completed'
                  ? 'Completed'
                  : 'Scanning Live Website'}
              </span>
            </div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-900 dark:text-white truncate flex items-center gap-2">
              <Globe className="w-5 h-5 text-slate-400 shrink-0" />
              {status?.domain || 'Preparing scan…'}
            </h1>
            {status?.url && (
              <p className="text-xs font-mono text-slate-500 dark:text-slate-400 truncate mt-0.5">
                {status.url}
              </p>
            )}
          </div>

          <div className="text-right shrink-0">
            <div className="text-3xl font-bold text-slate-900 dark:text-white">{progress}%</div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">Progress</div>
          </div>
        </div>

        {/* Progress Bar */}
        <div className="h-2.5 w-full rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden mb-8">
          <motion.div
            className={`h-full rounded-full ${
              status?.status === 'failed'
                ? 'bg-rose-500'
                : 'bg-gradient-to-r from-indigo-500 via-violet-500 to-blue-500'
            }`}
            initial={{ width: 0 }}
            animate={{ width: `${progress}%` }}
            transition={{ duration: 0.4, ease: 'easeOut' }}
          />
        </div>

        {/* Step List */}
        <ol className="space-y-3">
          {steps.map((step) => {
            const isRunning = step.status === 'running';
            const isDone = step.status === 'completed';
            const isWarn = step.status === 'warning';
            const isFail = step.status === 'failed';
            return (
              <li
                key={step.key}
                className={`flex items-start justify-between gap-3 p-3.5 rounded-xl border transition-colors ${
                  isRunning
                    ? 'border-indigo-500/50 bg-indigo-50/70 dark:bg-indigo-500/10'
                    : isFail
                    ? 'border-rose-500/50 bg-rose-50/70 dark:bg-rose-500/10'
                    : isWarn
                    ? 'border-amber-500/40 bg-amber-50/60 dark:bg-amber-500/10'
                    : isDone
                    ? 'border-slate-200/80 dark:border-slate-800 bg-slate-50/50 dark:bg-navy-850/60'
                    : 'border-slate-100 dark:border-slate-800/40 opacity-65'
                }`}
              >
                <div className="flex items-start gap-3 min-w-0">
                  <div className="mt-0.5 shrink-0">
                    {isDone && <CheckCircle2 className="w-4 h-4 text-emerald-500" />}
                    {isWarn && <AlertTriangle className="w-4 h-4 text-amber-500" />}
                    {isFail && <XCircle className="w-4 h-4 text-rose-500" />}
                    {isRunning && <Loader2 className="w-4 h-4 text-indigo-500 animate-spin" />}
                    {step.status === 'pending' && <Circle className="w-4 h-4 text-slate-400" />}
                  </div>
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-slate-900 dark:text-white">
                      {step.label}
                    </div>
                    {step.detail && (
                      <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5 break-words">
                        {step.detail}
                      </div>
                    )}
                  </div>
                </div>
                <span className="text-[11px] font-medium uppercase tracking-wider shrink-0 text-slate-500 dark:text-slate-400">
                  {step.status}
                </span>
              </li>
            );
          })}
        </ol>

        {error && (
          <div className="mt-6 p-4 rounded-xl border border-rose-500/40 bg-rose-50 dark:bg-rose-500/10 text-sm text-rose-700 dark:text-rose-300">
            <div className="font-semibold mb-1">Scan could not be completed</div>
            <p className="text-xs opacity-90">{error}</p>
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 mt-3 text-xs font-semibold underline"
            >
              Try another URL
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
