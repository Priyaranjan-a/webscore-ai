import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Accessibility,
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Code2,
  Download,
  ExternalLink,
  Eye,
  Gauge,
  Info,
  Layers,
  LayoutDashboard,
  Lightbulb,
  Loader2,
  RefreshCw,
  SearchCheck,
  Smartphone,
  Sparkles,
  X,
  XCircle,
  Copy,
  Check,
} from 'lucide-react';
import {
  ResponsiveContainer,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Cell,
} from 'recharts';
import {
  fetchScanResults,
  getPdfReportUrl,
  startAnalysis,
} from '../services/api';
import { ScoreRing, getScoreColor, getScoreTextClass } from '../components/ScoreRing';
import type { ScanResultFull } from '../types/webscore';

type TabKey =
  | 'overview'
  | 'ui_ux'
  | 'performance'
  | 'seo'
  | 'mobile'
  | 'accessibility'
  | 'enhancements'
  | 'recommendations';

const TABS: Array<{ key: TabKey; label: string; icon: any }> = [
  { key: 'overview', label: 'Overview', icon: LayoutDashboard },
  { key: 'ui_ux', label: 'UI/UX Design', icon: Eye },
  { key: 'performance', label: 'Performance', icon: Gauge },
  { key: 'seo', label: 'SEO', icon: SearchCheck },
  { key: 'mobile', label: 'Mobile', icon: Smartphone },
  { key: 'accessibility', label: 'Accessibility', icon: Accessibility },
  { key: 'enhancements', label: 'Enhancements', icon: Layers },
  { key: 'recommendations', label: 'AI Plan', icon: Lightbulb },
];

export function ResultsDashboard() {
  const { scanId } = useParams<{ scanId: string }>();
  const navigate = useNavigate();
  const [data, setData] = useState<ScanResultFull | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<TabKey>('overview');
  const [rescanning, setRescanning] = useState(false);
  const [lightbox, setLightbox] = useState<{ src: string; label: string } | null>(null);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [enhGroup, setEnhGroup] = useState<string>('All');
  const [enhOnlyMissing, setEnhOnlyMissing] = useState<boolean>(true);

  useEffect(() => {
    if (!scanId) return;
    setLoading(true);
    setError(null);
    fetchScanResults(scanId)
      .then((res) => setData(res))
      .catch((err) => setError(err?.message || 'Failed to load scan results.'))
      .finally(() => setLoading(false));
  }, [scanId]);

  const handleRescan = async () => {
    if (!data) return;
    setRescanning(true);
    try {
      const res = await startAnalysis(data.url, true);
      navigate(`/scan/${res.scan_id}`);
    } catch (err: any) {
      setError(err?.message || 'Unable to start re-scan.');
    } finally {
      setRescanning(false);
    }
  };

  const handleCopy = (code: string, idx: number) => {
    navigator.clipboard.writeText(code).catch(() => {});
    setCopiedIdx(idx);
    window.setTimeout(() => setCopiedIdx(null), 1600);
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 space-y-6">
        <div className="ws-surface p-8 h-44 animate-pulse" />
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="ws-surface h-28 animate-pulse" />
          ))}
        </div>
        <div className="ws-surface h-96 animate-pulse" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-16 text-center">
        <div className="ws-surface p-8">
          <XCircle className="w-10 h-10 text-rose-500 mx-auto mb-3" />
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">
            Could not load report
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-2">{error}</p>
          <div className="mt-6 flex items-center justify-center gap-3">
            <Link
              to="/"
              className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-500"
            >
              Run New Scan
            </Link>
            <Link
              to="/history"
              className="px-4 py-2 rounded-xl border border-slate-300 dark:border-slate-700 text-sm font-medium text-slate-700 dark:text-slate-200"
            >
              View History
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const breakdown = data.overall.breakdown || [];
  const radarData = breakdown.map((b) => ({
    subject: b.label.replace(' Responsiveness', '').replace(' Design', ''),
    score: b.available && b.score !== null ? b.score : 0,
    available: b.available,
  }));

  const payloadData = data.performance.resources
    ? [
        { name: 'JS', kb: data.performance.resources.js_kb || 0, color: '#F59E0B' },
        { name: 'CSS', kb: data.performance.resources.css_kb || 0, color: '#3B82F6' },
        { name: 'Images', kb: data.performance.resources.image_kb || 0, color: '#10B981' },
        { name: 'Fonts', kb: data.performance.resources.font_kb || 0, color: '#8B5CF6' },
        { name: 'HTML', kb: data.performance.resources.html_kb || 0, color: '#6366F1' },
        { name: 'Other', kb: data.performance.resources.other_kb || 0, color: '#64748B' },
      ]
    : [];

  const desktopShot = data.screenshots?.desktop;
  const mobileShot = data.screenshots?.mobile;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Top breadcrumb */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/history"
          className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-indigo-500 dark:text-slate-400 dark:hover:text-indigo-400"
        >
          <ArrowLeft className="w-4 h-4" /> Scan History
        </Link>
        <div className="flex items-center gap-2">
          <button
            onClick={handleRescan}
            disabled={rescanning}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-navy-900 text-slate-700 dark:text-slate-200 hover:border-indigo-400 transition-colors"
          >
            {rescanning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
            Re-scan
          </button>
          <a
            href={getPdfReportUrl(data.scan_id)}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 hover:from-indigo-500 hover:to-blue-500 text-white shadow-lg shadow-indigo-600/20 transition-all"
          >
            <Download className="w-3.5 h-3.5" /> Download PDF Report
          </a>
        </div>
      </div>

      {/* HERO SUMMARY CARD */}
      <section className="ws-surface p-6 sm:p-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-8 space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300 border border-indigo-200/70 dark:border-indigo-500/25">
                <Sparkles className="w-3 h-3" /> {data.classification.category}
              </span>
              {data.classification.industry && (
                <span className="text-xs px-2.5 py-1 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                  {data.classification.industry}
                </span>
              )}
              {data.classification.confidence !== null && (
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  Confidence: {Math.round(data.classification.confidence * 100)}% ({data.classification.source})
                </span>
              )}
            </div>

            <div>
              <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white break-words">
                {data.site_name || data.domain}
              </h1>
              <a
                href={data.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-sm font-mono text-indigo-600 dark:text-indigo-400 hover:underline mt-1 break-all"
              >
                {data.url} <ExternalLink className="w-3.5 h-3.5 shrink-0" />
              </a>
            </div>

            <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed max-w-2xl">
              {data.classification.purpose}
            </p>

            <div className="flex flex-wrap gap-x-6 gap-y-2 text-xs text-slate-500 dark:text-slate-400 pt-1">
              <span>
                <strong className="text-slate-700 dark:text-slate-200">Target audience:</strong>{' '}
                {data.classification.target_audience}
              </span>
              <span>
                <strong className="text-slate-700 dark:text-slate-200">Scanned:</strong>{' '}
                {new Date(data.completed_at || data.created_at).toLocaleString()}
              </span>
              {data.scan_duration_seconds && (
                <span>
                  <strong className="text-slate-700 dark:text-slate-200">Duration:</strong>{' '}
                  {data.scan_duration_seconds}s
                </span>
              )}
            </div>

            {data.overall.is_partial && (
              <div className="flex items-start gap-2.5 p-3 rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/30 text-xs text-amber-800 dark:text-amber-200">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-500" />
                <span>{data.overall.note}</span>
              </div>
            )}
          </div>

          <div className="lg:col-span-4 flex flex-col items-center justify-center lg:border-l border-slate-200 dark:border-slate-800 lg:pl-8">
            <ScoreRing
              score={data.overall.score}
              grade={data.overall.grade}
              size={172}
              strokeWidth={13}
              label={data.overall.is_partial ? `Partial (${data.overall.active_weight_pct}% wt.)` : 'Overall Score'}
            />
            <div className="mt-3 text-center text-[11px] text-slate-500 dark:text-slate-400 max-w-[230px]">
              UI/UX 25% &bull; Performance 25% &bull; Mobile 20% &bull; SEO 15% &bull; A11y 15%
            </div>
          </div>
        </div>
      </section>

      {/* 5 CATEGORY SCORE CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {breakdown.map((b) => (
          <button
            key={b.key}
            onClick={() => setTab(b.key as TabKey)}
            className="ws-surface p-4 text-left hover:border-indigo-400/60 dark:hover:border-indigo-500/40 transition-all group"
          >
            <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
              <span className="font-medium truncate">{b.label}</span>
              <span className="font-mono">{Math.round(b.weight * 100)}%</span>
            </div>
            <div className="mt-2 flex items-baseline gap-1.5">
              {b.available && b.score !== null ? (
                <>
                  <span className={`text-2xl font-bold ${getScoreTextClass(b.score)}`}>
                    {Math.round(b.score)}
                  </span>
                  <span className="text-xs text-slate-400">/100</span>
                </>
              ) : (
                <span className="text-sm font-semibold text-amber-500 dark:text-amber-400">
                  Unavailable
                </span>
              )}
            </div>
            <div className="mt-2.5 h-1.5 w-full rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-700"
                style={{
                  width: b.available && b.score !== null ? `${b.score}%` : '0%',
                  backgroundColor: getScoreColor(b.available ? b.score : null),
                }}
              />
            </div>
            {!b.available && (
              <p className="mt-1.5 text-[10px] text-slate-500 dark:text-slate-400 line-clamp-2">
                {b.reason}
              </p>
            )}
          </button>
        ))}
      </div>

      {/* TAB NAVIGATION */}
      <div className="flex items-center gap-1.5 overflow-x-auto pb-1 border-b border-slate-200 dark:border-slate-800">
        {TABS.map((t) => {
          const Icon = t.icon;
          const active = tab === t.key;
          return (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              className={`inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium rounded-t-xl whitespace-nowrap border-b-2 transition-colors ${
                active
                  ? 'border-indigo-500 text-indigo-600 dark:text-indigo-400 bg-indigo-50/50 dark:bg-indigo-500/10'
                  : 'border-transparent text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              <Icon className="w-4 h-4" />
              {t.label}
              {t.key === 'recommendations' && data.recommendations.length > 0 && (
                <span className="text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-indigo-600 text-white">
                  {data.recommendations.length}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* TAB: OVERVIEW */}
      {tab === 'overview' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Radar Chart */}
            <div className="lg:col-span-5 ws-surface p-6">
              <h3 className="font-semibold text-slate-900 dark:text-white mb-1">
                Category Balance
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
                Unavailable categories render at 0 on the radar axis and are excluded from scoring.
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <RadarChart data={radarData}>
                    <PolarGrid stroke="#334155" strokeOpacity={0.5} />
                    <PolarAngleAxis dataKey="subject" tick={{ fill: '#94A3B8', fontSize: 12 }} />
                    <PolarRadiusAxis domain={[0, 100]} tick={{ fill: '#64748B', fontSize: 10 }} />
                    <Radar
                      name="Score"
                      dataKey="score"
                      stroke="#6366F1"
                      fill="#6366F1"
                      fillOpacity={0.3}
                    />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Strengths & Weaknesses */}
            <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-6">
              <div className="ws-surface p-6">
                <h3 className="font-semibold text-slate-900 dark:text-white flex items-center gap-2 mb-4">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" /> Key Strengths
                </h3>
                {data.overall.strengths.length > 0 ? (
                  <ul className="space-y-2.5 text-sm text-slate-600 dark:text-slate-300">
                    {data.overall.strengths.map((s) => (
                      <li key={s} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-2 shrink-0" />
                        <span>{s}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">No high-scoring signals highlighted yet.</p>
                )}
              </div>

              <div className="ws-surface p-6">
                <h3 className="font-semibold text-slate-900 dark:text-white flex items-center gap-2 mb-4">
                  <AlertTriangle className="w-4 h-4 text-amber-500" /> Areas to Improve
                </h3>
                {data.overall.weaknesses.length > 0 ? (
                  <ul className="space-y-2.5 text-sm text-slate-600 dark:text-slate-300">
                    {data.overall.weaknesses.map((w) => (
                      <li key={w} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-amber-500 mt-2 shrink-0" />
                        <span>{w}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-slate-500">No major weaknesses flagged in automated checks.</p>
                )}
              </div>
            </div>
          </div>

          {/* Desktop & Mobile Screenshots */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-8 ws-surface p-5">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-semibold text-slate-900 dark:text-white text-sm">
                  Desktop Screenshot (1440&times;900)
                </h3>
                {desktopShot && (
                  <button
                    onClick={() => setLightbox({ src: desktopShot, label: 'Desktop (1440px)' })}
                    className="text-xs text-indigo-500 hover:underline"
                  >
                    Enlarge
                  </button>
                )}
              </div>
              {desktopShot ? (
                <img
                  src={desktopShot}
                  alt={`Desktop screenshot of ${data.domain}`}
                  loading="lazy"
                  onClick={() => setLightbox({ src: desktopShot, label: 'Desktop (1440px)' })}
                  className="w-full rounded-xl border border-slate-200 dark:border-slate-800 cursor-zoom-in object-cover object-top max-h-[420px]"
                />
              ) : (
                <div className="ws-surface-muted h-64 flex items-center justify-center text-sm text-slate-500">
                  Desktop screenshot unavailable.
                </div>
              )}
            </div>

            <div className="lg:col-span-4 ws-surface p-5 flex flex-col">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-semibold text-slate-900 dark:text-white text-sm">
                  Mobile Screenshot (390&times;844)
                </h3>
                {mobileShot && (
                  <button
                    onClick={() => setLightbox({ src: mobileShot, label: 'Mobile (390px)' })}
                    className="text-xs text-indigo-500 hover:underline"
                  >
                    Enlarge
                  </button>
                )}
              </div>
              {mobileShot ? (
                <div className="flex-1 flex items-center justify-center">
                  <img
                    src={mobileShot}
                    alt={`Mobile screenshot of ${data.domain}`}
                    loading="lazy"
                    onClick={() => setLightbox({ src: mobileShot, label: 'Mobile (390px)' })}
                    className="max-h-[420px] rounded-2xl border-4 border-slate-800 dark:border-slate-700 cursor-zoom-in shadow-xl"
                  />
                </div>
              ) : (
                <div className="ws-surface-muted h-64 flex items-center justify-center text-sm text-slate-500">
                  Mobile screenshot unavailable.
                </div>
              )}
            </div>
          </div>

          {/* Score Contribution Table */}
          <div className="ws-surface overflow-x-auto">
            <div className="p-5 border-b border-slate-200 dark:border-slate-800">
              <h3 className="font-semibold text-slate-900 dark:text-white text-sm">
                Deterministic Score Formula Breakdown
              </h3>
            </div>
            <table className="w-full text-sm text-left min-w-[600px]">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-[11px] uppercase tracking-wider text-slate-500">
                  <th className="py-3 px-5">Category</th>
                  <th className="py-3 px-4">Score</th>
                  <th className="py-3 px-4">Base Weight</th>
                  <th className="py-3 px-4">Effective Weight</th>
                  <th className="py-3 px-5 text-right">Contribution</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                {breakdown.map((b) => (
                  <tr key={b.key}>
                    <td className="py-3 px-5 font-medium text-slate-900 dark:text-white">{b.label}</td>
                    <td className={`py-3 px-4 font-semibold ${getScoreTextClass(b.score)}`}>
                      {b.available && b.score !== null ? `${b.score}/100` : 'Unavailable'}
                    </td>
                    <td className="py-3 px-4 text-slate-500">{Math.round(b.weight * 100)}%</td>
                    <td className="py-3 px-4 text-slate-500">
                      {b.available ? `${(b.effective_weight * 100).toFixed(1)}%` : '0%'}
                    </td>
                    <td className="py-3 px-5 text-right font-mono text-slate-800 dark:text-slate-200">
                      {b.available ? b.contribution.toFixed(1) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB: UI/UX DESIGN */}
      {tab === 'ui_ux' && (
        <div className="space-y-6">
          {!data.ui_ux.available && (
            <div className="p-4 rounded-xl border border-amber-300 dark:border-amber-500/30 bg-amber-50 dark:bg-amber-500/10 text-sm text-amber-800 dark:text-amber-200 flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 shrink-0 text-amber-500 mt-0.5" />
              <div>
                <div className="font-semibold">AI Vision UI/UX Score Unavailable</div>
                <p className="text-xs mt-1 opacity-90">{data.ui_ux.reason}</p>
              </div>
            </div>
          )}

          {data.ui_ux.available && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div className="ws-surface p-6">
                  <h3 className="font-semibold text-slate-900 dark:text-white mb-3 flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-500" /> Positive Visual Observations
                  </h3>
                  <ul className="space-y-2 text-sm text-slate-600 dark:text-slate-300">
                    {(data.ui_ux.positive_observations || []).map((o) => (
                      <li key={o} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-2 shrink-0" />
                        <span>{o}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="ws-surface p-6">
                  <h3 className="font-semibold text-slate-900 dark:text-white mb-3 flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 text-rose-500" /> Visual Design Problems
                  </h3>
                  <ul className="space-y-2 text-sm text-slate-600 dark:text-slate-300">
                    {(data.ui_ux.design_problems || []).map((p) => (
                      <li key={p} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-rose-500 mt-2 shrink-0" />
                        <span>{p}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {data.ui_ux.criteria_scores && Object.keys(data.ui_ux.criteria_scores).length > 0 && (
                <div className="ws-surface p-6">
                  <h3 className="font-semibold text-slate-900 dark:text-white mb-4">
                    Visual Evaluation Criteria ({data.ui_ux.source})
                  </h3>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                    {Object.entries(data.ui_ux.criteria_scores).map(([k, v]) => (
                      <div key={k} className="ws-surface-muted p-3">
                        <div className="text-[11px] capitalize text-slate-500 dark:text-slate-400">
                          {k.replace(/_/g, ' ')}
                        </div>
                        <div className={`text-xl font-bold mt-1 ${getScoreTextClass(Number(v))}`}>
                          {v}/100
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {(data.ui_ux.suggested_colors?.length || data.ui_ux.typography_suggestions?.length) ? (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  {data.ui_ux.suggested_colors && data.ui_ux.suggested_colors.length > 0 && (
                    <div className="ws-surface p-6">
                      <h3 className="font-semibold text-slate-900 dark:text-white mb-3">
                        Suggested Color Palette
                      </h3>
                      <div className="space-y-2.5">
                        {data.ui_ux.suggested_colors.map((c) => (
                          <div key={c.hex} className="flex items-center gap-3">
                            <span
                              className="w-9 h-9 rounded-lg border border-slate-300 dark:border-slate-700 shrink-0"
                              style={{ backgroundColor: c.hex }}
                            />
                            <div className="text-xs">
                              <div className="font-semibold text-slate-900 dark:text-white">
                                {c.name} <span className="font-mono text-slate-400">{c.hex}</span>
                              </div>
                              <div className="text-slate-500 dark:text-slate-400">{c.usage}</div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  {data.ui_ux.typography_suggestions && data.ui_ux.typography_suggestions.length > 0 && (
                    <div className="ws-surface p-6">
                      <h3 className="font-semibold text-slate-900 dark:text-white mb-3">
                        Typography Suggestions
                      </h3>
                      <ul className="space-y-2 text-sm text-slate-600 dark:text-slate-300">
                        {data.ui_ux.typography_suggestions.map((t) => (
                          <li key={t}>&bull; {t}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ) : null}
            </>
          )}

          {/* Measured DOM Design Tokens (always real!) */}
          {data.ui_ux.design_signals && (
            <div className="ws-surface p-6 space-y-5">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <h3 className="font-semibold text-slate-900 dark:text-white">
                  Measured Computed Design Signals (Playwright DOM)
                </h3>
                <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300">
                  Real Browser Measurement
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <MetricMini label="Body Font" value={data.ui_ux.design_signals.body_font || 'N/A'} />
                <MetricMini
                  label="Body Size"
                  value={data.ui_ux.design_signals.body_font_size_px ? `${data.ui_ux.design_signals.body_font_size_px}px` : 'N/A'}
                />
                <MetricMini
                  label="H1 / Body Ratio"
                  value={data.ui_ux.design_signals.heading_to_body_ratio ? `${data.ui_ux.design_signals.heading_to_body_ratio}x` : 'N/A'}
                />
                <MetricMini
                  label="Broken Images"
                  value={String(data.ui_ux.design_signals.broken_images ?? 0)}
                />
                <MetricMini
                  label="Small Buttons (<32px)"
                  value={String(data.ui_ux.design_signals.small_button_count ?? 0)}
                />
                <MetricMini
                  label="Nav Links"
                  value={String(data.ui_ux.design_signals.nav_link_count ?? 0)}
                />
                <MetricMini
                  label="Word Count"
                  value={String(data.ui_ux.design_signals.word_count ?? 0)}
                />
                <MetricMini
                  label="Distorted Images"
                  value={String(data.ui_ux.design_signals.distorted_images ?? 0)}
                />
              </div>

              {(data.ui_ux.design_signals.dominant_bg_colors?.length ||
                data.ui_ux.design_signals.dominant_text_colors?.length) ? (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
                  <div>
                    <div className="text-xs font-medium text-slate-500 dark:text-slate-400 mb-2">
                      Detected Background Colors
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {(data.ui_ux.design_signals.dominant_bg_colors || []).map((c: any) => (
                        <div
                          key={c.value}
                          className="inline-flex items-center gap-2 px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-mono"
                        >
                          <span
                            className="w-4 h-4 rounded border border-slate-400/50"
                            style={{ backgroundColor: c.value }}
                          />
                          {c.value}
                        </div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-medium text-slate-500 dark:text-slate-400 mb-2">
                      Detected Text Colors
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {(data.ui_ux.design_signals.dominant_text_colors || []).map((c: any) => (
                        <div
                          key={c.value}
                          className="inline-flex items-center gap-2 px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-mono"
                        >
                          <span
                            className="w-4 h-4 rounded border border-slate-400/50"
                            style={{ backgroundColor: c.value }}
                          />
                          {c.value}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              ) : null}
            </div>
          )}

          {data.ui_ux.interaction_testing_needed && data.ui_ux.interaction_testing_needed.length > 0 && (
            <div className="ws-surface p-5 flex items-start gap-3">
              <Info className="w-4 h-4 text-indigo-500 shrink-0 mt-0.5" />
              <div className="text-xs text-slate-600 dark:text-slate-300">
                <div className="font-semibold text-slate-900 dark:text-white mb-1">
                  Items Requiring Interactive Testing (Beyond Static Screenshots)
                </div>
                <ul className="space-y-1">
                  {data.ui_ux.interaction_testing_needed.map((i) => (
                    <li key={i}>&bull; {i}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB: PERFORMANCE */}
      {tab === 'performance' && (
        <div className="space-y-6">
          <div className="ws-surface p-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs uppercase tracking-wider font-semibold text-indigo-500 dark:text-indigo-400">
                Data Source Attribution
              </div>
              <div className="font-semibold text-slate-900 dark:text-white mt-0.5">
                {data.performance.source}
              </div>
              {data.performance.notes && (
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-3xl">
                  {data.performance.notes}
                </p>
              )}
            </div>
            <span
              className={`text-xs font-medium px-3 py-1 rounded-full ${
                data.performance.field_data_available
                  ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300'
                  : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              {data.performance.field_data_available ? 'Field Data (CrUX) Available' : 'Lab Data Only'}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <CwvCard
              name="LCP"
              full="Largest Contentful Paint"
              labValue={data.performance.lcp_ms !== null ? `${Math.round(data.performance.lcp_ms)} ms` : 'N/A'}
              fieldValue={data.performance.field_metrics?.lcp_ms ? `${Math.round(data.performance.field_metrics.lcp_ms)} ms` : null}
              target="≤ 2500 ms"
            />
            <CwvCard
              name="INP"
              full="Interaction to Next Paint"
              labValue="Field data required"
              fieldValue={data.performance.inp_ms !== null ? `${Math.round(data.performance.inp_ms)} ms` : null}
              target="≤ 200 ms"
            />
            <CwvCard
              name="CLS"
              full="Cumulative Layout Shift"
              labValue={data.performance.cls !== null ? String(data.performance.cls) : 'N/A'}
              fieldValue={data.performance.field_metrics?.cls !== undefined && data.performance.field_metrics?.cls !== null ? String(data.performance.field_metrics.cls) : null}
              target="≤ 0.1"
            />
            <CwvCard
              name="FCP"
              full="First Contentful Paint"
              labValue={data.performance.fcp_ms !== null ? `${Math.round(data.performance.fcp_ms)} ms` : 'N/A'}
              fieldValue={data.performance.field_metrics?.fcp_ms ? `${Math.round(data.performance.field_metrics.fcp_ms)} ms` : null}
              target="≤ 1800 ms"
            />
            <CwvCard
              name="TBT"
              full="Total Blocking Time"
              labValue={data.performance.tbt_ms !== null ? `${Math.round(data.performance.tbt_ms)} ms` : 'N/A'}
              fieldValue={null}
              target="≤ 200 ms (lab)"
            />
            <CwvCard
              name="TTFB"
              full="Time to First Byte"
              labValue={data.performance.ttfb_ms !== null ? `${Math.round(data.performance.ttfb_ms)} ms` : 'N/A'}
              fieldValue={data.performance.field_metrics?.ttfb_ms ? `${Math.round(data.performance.field_metrics.ttfb_ms)} ms` : null}
              target="≤ 800 ms"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-6 ws-surface p-6">
              <h3 className="font-semibold text-slate-900 dark:text-white mb-1">
                Resource Payload Breakdown (KB)
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
                Total requests: {data.performance.resources?.total_requests ?? 0} &bull; Total transferred:{' '}
                {data.performance.resources?.total_kb ?? 0} KB
              </p>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={payloadData} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                    <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 12 }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0E162B',
                        border: '1px solid #334155',
                        borderRadius: '10px',
                        color: '#F8FAFC',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="kb" radius={[6, 6, 0, 0]} maxBarSize={44}>
                      {payloadData.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="lg:col-span-6 ws-surface p-6">
              <h3 className="font-semibold text-slate-900 dark:text-white mb-4">
                Detected Bottlenecks &amp; Fixes
              </h3>
              {(data.performance.problems || []).length > 0 ? (
                <ul className="space-y-3">
                  {(data.performance.problems || []).map((p, idx) => (
                    <li key={idx} className="ws-surface-muted p-3 flex items-start justify-between gap-3">
                      <div>
                        <div className="text-sm font-medium text-slate-900 dark:text-white">{p.title}</div>
                        {p.detail && <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{p.detail}</div>}
                      </div>
                      <span
                        className={`text-[10px] font-semibold uppercase px-2 py-0.5 rounded-full shrink-0 ${
                          p.severity === 'high'
                            ? 'bg-rose-100 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300'
                            : 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300'
                        }`}
                      >
                        {p.severity}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-emerald-600 dark:text-emerald-400 flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4" /> No major performance bottlenecks flagged.
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB: SEO */}
      {tab === 'seo' && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <MetricMini label="Passed Checks" value={String(data.seo.passed_count)} tone="emerald" />
            <MetricMini label="Warnings" value={String(data.seo.warning_count)} tone="amber" />
            <MetricMini label="Failed Checks" value={String(data.seo.failed_count)} tone="rose" />
            <MetricMini label="Internal Links" value={String(data.seo.internal_links_count)} />
          </div>

          <div className="ws-surface divide-y divide-slate-100 dark:divide-slate-800/70">
            {data.seo.findings.map((f) => (
              <div key={f.check_key} className="p-5 flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                <div className="flex items-start gap-3 min-w-0">
                  <div className="mt-0.5 shrink-0">
                    {f.status === 'passed' && <CheckCircle2 className="w-5 h-5 text-emerald-500" />}
                    {f.status === 'warning' && <AlertTriangle className="w-5 h-5 text-amber-500" />}
                    {f.status === 'failed' && <XCircle className="w-5 h-5 text-rose-500" />}
                    {f.status === 'info' && <Info className="w-5 h-5 text-blue-500" />}
                  </div>
                  <div className="min-w-0">
                    <div className="font-semibold text-sm text-slate-900 dark:text-white flex flex-wrap items-center gap-2">
                      <span>{f.title}</span>
                      {f.value && (
                        <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 truncate max-w-xs">
                          {f.value}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">{f.message}</p>
                    {f.recommendation && (
                      <p className="text-xs text-indigo-600 dark:text-indigo-400 mt-1">
                        Fix: {f.recommendation}
                      </p>
                    )}
                  </div>
                </div>
                <span
                  className={`text-[10px] font-bold uppercase px-2.5 py-1 rounded-full self-start shrink-0 ${
                    f.status === 'passed'
                      ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300'
                      : f.status === 'warning'
                      ? 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300'
                      : f.status === 'failed'
                      ? 'bg-rose-100 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300'
                      : 'bg-blue-100 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300'
                  }`}
                >
                  {f.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB: MOBILE */}
      {tab === 'mobile' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {(data.mobile.viewports || []).map((vp) => {
              const shot = data.screenshots?.[vp.key];
              return (
                <div key={vp.key} className="ws-surface overflow-hidden flex flex-col">
                  <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
                    <div>
                      <div className="font-semibold text-sm text-slate-900 dark:text-white">
                        {vp.label}
                      </div>
                      <div className="text-[11px] font-mono text-slate-500">
                        {vp.width}&times;{vp.height}px
                      </div>
                    </div>
                    <span
                      className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                        vp.has_horizontal_overflow
                          ? 'bg-rose-100 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300'
                          : 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300'
                      }`}
                    >
                      {vp.has_horizontal_overflow ? `Overflow +${vp.overflow_px}px` : 'No Overflow'}
                    </span>
                  </div>
                  {shot ? (
                    <div
                      className="bg-slate-100 dark:bg-navy-950 p-3 flex items-center justify-center h-56 cursor-zoom-in"
                      onClick={() => setLightbox({ src: shot, label: `${vp.label} (${vp.width}px)` })}
                    >
                      <img
                        src={shot}
                        alt={`${vp.label} viewport`}
                        loading="lazy"
                        className="max-h-full max-w-full rounded-lg border border-slate-300 dark:border-slate-700 shadow"
                      />
                    </div>
                  ) : null}
                  <div className="p-4 text-xs space-y-1.5 flex-1">
                    <div className="flex justify-between text-slate-500 dark:text-slate-400">
                      <span>Small text (&lt;12px)</span>
                      <span className="font-medium text-slate-800 dark:text-slate-200">{vp.small_text_count}</span>
                    </div>
                    <div className="flex justify-between text-slate-500 dark:text-slate-400">
                      <span>Oversized images</span>
                      <span className="font-medium text-slate-800 dark:text-slate-200">{vp.oversized_images}</span>
                    </div>
                    {vp.is_mobile && (
                      <div className="flex justify-between text-slate-500 dark:text-slate-400">
                        <span>Small tap targets (&lt;36px)</span>
                        <span className="font-medium text-slate-800 dark:text-slate-200">{vp.small_tap_targets}</span>
                      </div>
                    )}
                    {vp.issues.length > 0 && (
                      <ul className="pt-2 border-t border-slate-100 dark:border-slate-800 space-y-1 text-rose-600 dark:text-rose-400">
                        {vp.issues.map((i) => (
                          <li key={i}>&bull; {i}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* TAB: ACCESSIBILITY */}
      {tab === 'accessibility' && (
        <div className="space-y-6">
          <div className="p-4 rounded-xl border border-indigo-200 dark:border-indigo-500/30 bg-indigo-50/70 dark:bg-indigo-500/10 text-xs text-indigo-800 dark:text-indigo-200 flex items-start gap-2.5">
            <Info className="w-4 h-4 shrink-0 mt-0.5 text-indigo-500" />
            <span>{data.accessibility.disclaimer}</span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
            <MetricMini label="Critical" value={String(data.accessibility.summary?.critical ?? 0)} tone="rose" />
            <MetricMini label="Serious" value={String(data.accessibility.summary?.serious ?? 0)} tone="amber" />
            <MetricMini label="Moderate" value={String(data.accessibility.summary?.moderate ?? 0)} />
            <MetricMini label="Minor" value={String(data.accessibility.summary?.minor ?? 0)} />
            <MetricMini label="Passed Rules" value={String(data.accessibility.passes_count ?? 0)} tone="emerald" />
          </div>

          {!data.accessibility.available ? (
            <div className="ws-surface p-8 text-center text-sm text-amber-500">
              {data.accessibility.reason}
            </div>
          ) : data.accessibility.violations.length === 0 ? (
            <div className="ws-surface p-8 text-center">
              <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto mb-2" />
              <h3 className="font-semibold text-slate-900 dark:text-white">
                No automated axe-core violations found
              </h3>
              <p className="text-xs text-slate-500 mt-1">
                Passed {data.accessibility.passes_count} automated rules (axe-core v{data.accessibility.axe_version}).
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {data.accessibility.violations.map((v) => (
                <div key={v.rule_id} className="ws-surface p-5 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span
                          className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-full ${
                            v.impact === 'critical'
                              ? 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300'
                              : v.impact === 'serious'
                              ? 'bg-orange-100 text-orange-700 dark:bg-orange-500/20 dark:text-orange-300'
                              : v.impact === 'moderate'
                              ? 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300'
                              : 'bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-200'
                          }`}
                        >
                          {v.impact}
                        </span>
                        <span className="font-mono text-sm font-semibold text-slate-900 dark:text-white">
                          {v.rule_id}
                        </span>
                        <span className="text-xs text-slate-500">({v.nodes_count} element{v.nodes_count === 1 ? '' : 's'})</span>
                      </div>
                      <p className="text-sm text-slate-700 dark:text-slate-200 mt-1">{v.help}</p>
                      <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{v.description}</p>
                    </div>
                    {v.help_url && (
                      <a
                        href={v.help_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-indigo-500 hover:underline inline-flex items-center gap-1"
                      >
                        Guidance <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                  {v.sample_nodes && v.sample_nodes.length > 0 && (
                    <pre className="p-3 rounded-xl bg-slate-900 text-slate-100 text-xs font-mono overflow-x-auto">
                      {v.sample_nodes[0].html}
                    </pre>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB: AI RECOMMENDATIONS */}
      {tab === 'recommendations' && (
        <div className="space-y-4">
          <div className="ws-surface p-4 flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="text-slate-600 dark:text-slate-300">
              <strong className="text-slate-900 dark:text-white">Recommendation Source:</strong>{' '}
              {data.recommendations_source}
            </span>
            <span className="text-slate-400">
              Ordered by priority &mdash; fix #1 first.
            </span>
          </div>

          {data.recommendations.length === 0 ? (
            <div className="ws-surface p-10 text-center">
              <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto mb-2" />
              <div className="font-semibold text-slate-900 dark:text-white">No critical fixes required!</div>
            </div>
          ) : (
            data.recommendations.map((r, idx) => (
              <div key={`${r.title}-${idx}`} className="ws-surface p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className="w-7 h-7 rounded-lg bg-indigo-500/15 text-indigo-600 dark:text-indigo-300 font-mono font-bold text-xs flex items-center justify-center">
                      #{r.fix_order}
                    </span>
                    <h3 className="font-semibold text-slate-900 dark:text-white">{r.title}</h3>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      {r.category}
                    </span>
                    <span
                      className={`text-[11px] font-bold uppercase px-2.5 py-0.5 rounded-full ${
                        r.priority === 'Critical'
                          ? 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300'
                          : r.priority === 'High'
                          ? 'bg-orange-100 text-orange-700 dark:bg-orange-500/20 dark:text-orange-300'
                          : r.priority === 'Medium'
                          ? 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300'
                          : 'bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-300'
                      }`}
                    >
                      {r.priority}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="ws-surface-muted p-3.5">
                    <div className="font-semibold text-slate-900 dark:text-white mb-1">What is wrong</div>
                    <p className="text-slate-600 dark:text-slate-300 leading-relaxed">{r.what_is_wrong}</p>
                  </div>
                  <div className="ws-surface-muted p-3.5">
                    <div className="font-semibold text-slate-900 dark:text-white mb-1">Why it matters</div>
                    <p className="text-slate-600 dark:text-slate-300 leading-relaxed">{r.why_it_matters}</p>
                  </div>
                  <div className="ws-surface-muted p-3.5">
                    <div className="font-semibold text-slate-900 dark:text-white mb-1">User impact</div>
                    <p className="text-slate-600 dark:text-slate-300 leading-relaxed">{r.user_impact}</p>
                  </div>
                  <div className="ws-surface-muted p-3.5">
                    <div className="font-semibold text-indigo-600 dark:text-indigo-400 mb-1">How to fix</div>
                    <p className="text-slate-700 dark:text-slate-200 leading-relaxed">{r.how_to_fix}</p>
                  </div>
                </div>

                {r.code_example && (
                  <div className="relative">
                    <div className="flex items-center justify-between px-3.5 py-2 rounded-t-xl bg-slate-950 text-slate-400 text-[11px] font-mono border border-slate-800 border-b-0">
                      <span className="inline-flex items-center gap-1.5">
                        <Code2 className="w-3.5 h-3.5" /> {r.code_language || 'code'}
                      </span>
                      <button
                        onClick={() => handleCopy(r.code_example!, idx)}
                        className="inline-flex items-center gap-1 hover:text-white"
                      >
                        {copiedIdx === idx ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                        {copiedIdx === idx ? 'Copied' : 'Copy'}
                      </button>
                    </div>
                    <pre className="p-4 rounded-b-xl bg-slate-900 text-indigo-100 text-xs font-mono overflow-x-auto border border-slate-800">
                      <code>{r.code_example}</code>
                    </pre>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {/* TAB: ENHANCEMENTS & COMPATIBILITY */}
      {tab === 'enhancements' && (
        <div className="space-y-6">
          {!data.enhancements || !data.enhancements.available ? (
            <div className="ws-surface p-8 text-center text-sm text-slate-500 dark:text-slate-400">
              Enhancement &amp; Compatibility analysis is not available for this older scan. Click <strong>Re-scan</strong> above to generate it.
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <MetricMini
                  label="Readiness Score"
                  value={data.enhancements.score !== null ? `${data.enhancements.score}/100` : 'N/A'}
                  tone={
                    (data.enhancements.score ?? 0) >= 80
                      ? 'emerald'
                      : (data.enhancements.score ?? 0) >= 55
                      ? 'amber'
                      : 'rose'
                  }
                />
                <MetricMini label="Already Present" value={String(data.enhancements.present_count)} tone="emerald" />
                <MetricMini label="Partial" value={String(data.enhancements.partial_count)} tone="amber" />
                <MetricMini label="Recommended to Add" value={String(data.enhancements.missing_count)} tone="rose" />
              </div>

              <div className="ws-surface p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  {['All', ...(data.enhancements.groups || [])].map((g) => (
                    <button
                      key={g}
                      onClick={() => setEnhGroup(g)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                        enhGroup === g
                          ? 'bg-indigo-600 text-white'
                          : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
                      }`}
                    >
                      {g}
                    </button>
                  ))}
                </div>
                <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-600 dark:text-slate-300 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={enhOnlyMissing}
                    onChange={(e) => setEnhOnlyMissing(e.target.checked)}
                    className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  Show only items to add / improve
                </label>
              </div>

              <div className="space-y-4">
                {data.enhancements.items
                  .filter((item) => enhGroup === 'All' || item.group === enhGroup)
                  .filter((item) => !enhOnlyMissing || item.status !== 'present')
                  .map((item, idx) => (
                    <div key={item.key} className="ws-surface p-5 space-y-3">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span
                              className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-full ${
                                item.status === 'present'
                                  ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300'
                                  : item.status === 'partial'
                                  ? 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300'
                                  : 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300'
                              }`}
                            >
                              {item.status === 'present' ? 'Present' : item.status === 'partial' ? 'Partial' : 'Add This'}
                            </span>
                            <span className="text-[11px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                              {item.group}
                            </span>
                            <span
                              className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                                item.impact === 'High'
                                  ? 'bg-indigo-100 text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-300'
                                  : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                              }`}
                            >
                              {item.impact} Impact
                            </span>
                          </div>
                          <h3 className="font-semibold text-base text-slate-900 dark:text-white mt-2">
                            {item.title}
                          </h3>
                        </div>
                        {item.current_value && (
                          <span className="text-[11px] font-mono px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-navy-850 text-slate-600 dark:text-slate-300 max-w-xs truncate">
                            {item.current_value}
                          </span>
                        )}
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                        <div className="ws-surface-muted p-3">
                          <div className="font-semibold text-slate-900 dark:text-white mb-0.5">
                            Why this makes your site smoother &amp; more compatible
                          </div>
                          <p className="text-slate-600 dark:text-slate-300 leading-relaxed">{item.why}</p>
                        </div>
                        <div className="ws-surface-muted p-3">
                          <div className="font-semibold text-indigo-600 dark:text-indigo-400 mb-0.5">
                            How to add it
                          </div>
                          <p className="text-slate-700 dark:text-slate-200 leading-relaxed">{item.how}</p>
                        </div>
                      </div>

                      {item.snippet && item.status !== 'present' && (
                        <div className="relative">
                          <div className="flex items-center justify-between px-3.5 py-1.5 rounded-t-xl bg-slate-950 text-slate-400 text-[11px] font-mono border border-slate-800 border-b-0">
                            <span className="inline-flex items-center gap-1.5">
                              <Code2 className="w-3.5 h-3.5" /> {item.snippet_lang || 'html'}
                            </span>
                            <button
                              onClick={() => handleCopy(item.snippet!, 500 + idx)}
                              className="inline-flex items-center gap-1 hover:text-white"
                            >
                              {copiedIdx === 500 + idx ? (
                                <Check className="w-3 h-3 text-emerald-400" />
                              ) : (
                                <Copy className="w-3 h-3" />
                              )}
                              {copiedIdx === 500 + idx ? 'Copied' : 'Copy'}
                            </button>
                          </div>
                          <pre className="p-3.5 rounded-b-xl bg-slate-900 text-indigo-100 text-xs font-mono overflow-x-auto border border-slate-800">
                            <code>{item.snippet}</code>
                          </pre>
                        </div>
                      )}
                    </div>
                  ))}
              </div>
            </>
          )}
        </div>
      )}

      {/* Lightbox Modal */}
      {lightbox && (
        <div
          className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setLightbox(null)}
        >
          <div className="relative max-w-5xl w-full max-h-[92vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between text-white mb-2 px-1">
              <span className="text-sm font-medium">{lightbox.label}</span>
              <button onClick={() => setLightbox(null)} className="p-1.5 rounded-lg hover:bg-white/10">
                <X className="w-5 h-5" />
              </button>
            </div>
            <img
              src={lightbox.src}
              alt={lightbox.label}
              className="max-h-[84vh] mx-auto rounded-xl border border-slate-700 shadow-2xl object-contain"
            />
          </div>
        </div>
      )}
    </div>
  );
}

function MetricMini({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: 'emerald' | 'amber' | 'rose';
}) {
  const toneClass =
    tone === 'emerald'
      ? 'text-emerald-600 dark:text-emerald-400'
      : tone === 'amber'
      ? 'text-amber-600 dark:text-amber-400'
      : tone === 'rose'
      ? 'text-rose-600 dark:text-rose-400'
      : 'text-slate-900 dark:text-white';
  return (
    <div className="ws-surface p-4">
      <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate">{label}</div>
      <div className={`text-xl font-bold mt-1 truncate ${toneClass}`}>{value}</div>
    </div>
  );
}

function CwvCard({
  name,
  full,
  labValue,
  fieldValue,
  target,
}: {
  name: string;
  full: string;
  labValue: string;
  fieldValue: string | null;
  target: string;
}) {
  return (
    <div className="ws-surface p-5 space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="text-lg font-bold text-slate-900 dark:text-white">{name}</div>
          <div className="text-[11px] text-slate-500 dark:text-slate-400">{full}</div>
        </div>
        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500">
          {target}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-100 dark:border-slate-800 text-xs">
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-400">Lab</div>
          <div className="font-semibold text-slate-900 dark:text-white mt-0.5">{labValue}</div>
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-400">Field (CrUX)</div>
          <div className={`font-semibold mt-0.5 ${fieldValue ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-400'}`}>
            {fieldValue || 'Unavailable'}
          </div>
        </div>
      </div>
    </div>
  );
}
