import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Clock, ExternalLink, Search, Trash2, ArrowRight, Globe } from 'lucide-react';
import { deleteHistoryItem, fetchHistory } from '../services/api';
import { getScoreTextClass } from '../components/ScoreRing';
import { UrlInputBar } from '../components/UrlInputBar';
import type { HistoryItem } from '../types/webscore';

const CATEGORIES = [
  'All',
  'SaaS',
  'E-commerce',
  'Business',
  'Portfolio',
  'Educational',
  'Blog',
  'News',
  'Entertainment',
  'Social Media',
  'Landing Page',
  'Government',
  'Other',
];

export function HistoryPage() {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('All');
  const [error, setError] = useState<string | null>(null);

  const load = async (q = search, cat = category) => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHistory(q, cat);
      setItems(data);
    } catch (err: any) {
      setError(err?.message || 'Could not load scan history.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [category]);

  const handleDelete = async (scanId: string) => {
    try {
      await deleteHistoryItem(scanId);
      setItems((prev) => prev.filter((i) => i.scan_id !== scanId));
    } catch (err: any) {
      setError(err?.message || 'Failed to delete scan.');
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6 mb-8">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2.5">
            <Clock className="w-7 h-7 text-indigo-500" /> Scan History
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Revisit saved analysis reports, compare scores, or launch a new website scan.
          </p>
        </div>
        <div className="w-full lg:w-[460px]">
          <UrlInputBar size="md" />
        </div>
      </div>

      {/* Filters */}
      <div className="ws-surface p-4 mb-6 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && load(search, category)}
            placeholder="Search by domain, name, or URL…"
            className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-850 text-slate-900 dark:text-white focus:outline-none focus:border-indigo-500"
          />
        </div>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="px-3 py-2 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-850 text-slate-900 dark:text-white focus:outline-none focus:border-indigo-500"
        >
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <button
          onClick={() => load(search, category)}
          className="px-4 py-2 text-sm font-medium rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white transition-colors"
        >
          Filter
        </button>
      </div>

      {error && (
        <div className="mb-4 p-3 rounded-xl bg-rose-50 dark:bg-rose-500/10 border border-rose-500/30 text-sm text-rose-600 dark:text-rose-400">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="ws-surface p-5 animate-pulse h-20" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="ws-surface p-12 text-center">
          <Globe className="w-10 h-10 text-slate-400 mx-auto mb-3" />
          <h3 className="font-semibold text-slate-900 dark:text-white">No saved scans yet</h3>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Run your first website analysis above to start building your report history.
          </p>
        </div>
      ) : (
        <div className="ws-surface overflow-x-auto">
          <table className="w-full text-left border-collapse min-w-[680px]">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                <th className="py-3.5 px-5">Website</th>
                <th className="py-3.5 px-4">Category</th>
                <th className="py-3.5 px-4">Score</th>
                <th className="py-3.5 px-4">Scanned</th>
                <th className="py-3.5 px-5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70 text-sm">
              {items.map((item) => (
                <tr
                  key={item.scan_id}
                  className="hover:bg-slate-50/70 dark:hover:bg-navy-850/60 transition-colors"
                >
                  <td className="py-4 px-5">
                    <div className="font-semibold text-slate-900 dark:text-white truncate max-w-[260px]">
                      {item.site_name || item.domain}
                    </div>
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-xs text-slate-500 hover:text-indigo-500 inline-flex items-center gap-1 mt-0.5"
                    >
                      {item.domain} <ExternalLink className="w-3 h-3" />
                    </a>
                  </td>
                  <td className="py-4 px-4">
                    <span className="text-xs font-medium px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300">
                      {item.category}
                    </span>
                  </td>
                  <td className="py-4 px-4">
                    <div className="flex items-center gap-2">
                      <span className={`font-bold text-base ${getScoreTextClass(item.overall_score)}`}>
                        {item.overall_score !== null ? `${Math.round(item.overall_score)}` : 'N/A'}
                      </span>
                      <span className="text-xs text-slate-400">({item.grade})</span>
                      {item.score_is_partial && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300">
                          Partial
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="py-4 px-4 text-xs text-slate-500 dark:text-slate-400">
                    {new Date(item.created_at).toLocaleString()}
                  </td>
                  <td className="py-4 px-5 text-right">
                    <div className="inline-flex items-center gap-2">
                      <Link
                        to={`/results/${item.scan_id}`}
                        className="inline-flex items-center gap-1 text-xs font-semibold px-3 py-1.5 rounded-lg bg-indigo-600/10 text-indigo-600 dark:bg-indigo-500/15 dark:text-indigo-300 hover:bg-indigo-600 hover:text-white transition-colors"
                      >
                        View Report <ArrowRight className="w-3 h-3" />
                      </Link>
                      <button
                        onClick={() => handleDelete(item.scan_id)}
                        title="Delete scan"
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-500/10 transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
