import { useState, FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Globe, Loader2, AlertCircle } from 'lucide-react';
import { startAnalysis, validateUrlClient } from '../services/api';

interface UrlInputBarProps {
  size?: 'lg' | 'md';
  initialUrl?: string;
}

export function UrlInputBar({ size = 'lg', initialUrl = '' }: UrlInputBarProps) {
  const [url, setUrl] = useState(initialUrl);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    const validationError = validateUrlClient(url);
    if (validationError) {
      setError(validationError);
      return;
    }

    setSubmitting(true);
    try {
      const normalized = url.trim().includes('://') ? url.trim() : `https://${url.trim()}`;
      const res = await startAnalysis(normalized);
      if (res.status === 'completed') {
        navigate(`/results/${res.scan_id}`);
      } else {
        navigate(`/scan/${res.scan_id}`);
      }
    } catch (err: any) {
      setError(err?.message || 'Unable to start scan. Please verify the backend is running.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="w-full max-w-2xl mx-auto">
      <form
        onSubmit={handleSubmit}
        noValidate
        className={`relative flex flex-col sm:flex-row items-stretch sm:items-center gap-2 p-2 rounded-2xl border bg-white dark:bg-navy-900/95 shadow-xl shadow-slate-900/5 dark:shadow-glow transition-all ${
          error
            ? 'border-rose-500/70 focus-within:ring-2 focus-within:ring-rose-500/30'
            : 'border-slate-200 dark:border-slate-700/80 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-500/25'
        }`}
      >
        <div className="flex items-center flex-1 min-w-0 px-3">
          <Globe className="w-5 h-5 text-slate-400 shrink-0 mr-2.5" />
          <input
            type="url"
            value={url}
            onChange={(e) => {
              setUrl(e.target.value);
              if (error) setError(null);
            }}
            placeholder="https://example.com"
            aria-label="Website URL to analyze"
            className={`w-full bg-transparent text-slate-900 dark:text-white placeholder:text-slate-400 focus:outline-none ${
              size === 'lg' ? 'py-2.5 text-base' : 'py-1.5 text-sm'
            }`}
            disabled={submitting}
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          className={`inline-flex items-center justify-center gap-2 font-semibold text-white rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 hover:from-indigo-500 hover:to-blue-500 disabled:opacity-60 transition-all shadow-lg shadow-indigo-600/25 shrink-0 ${
            size === 'lg' ? 'px-6 py-3 text-sm sm:text-base' : 'px-4 py-2 text-sm'
          }`}
        >
          {submitting ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Starting…
            </>
          ) : (
            <>
              Analyze Website
              <ArrowRight className="w-4 h-4" />
            </>
          )}
        </button>
      </form>

      {error && (
        <div
          role="alert"
          className="mt-2.5 flex items-center justify-center sm:justify-start gap-2 text-xs sm:text-sm text-rose-600 dark:text-rose-400 px-2"
        >
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
