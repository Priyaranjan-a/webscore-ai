import { Link } from 'react-router-dom';
import { Sparkles } from 'lucide-react';

export function Footer() {
  return (
    <footer className="border-t border-slate-200 dark:border-slate-800/80 bg-white/50 dark:bg-navy-950/90 mt-20">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          <div className="md:col-span-2 space-y-3">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 via-violet-500 to-blue-500 flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-white" />
              </div>
              <span className="font-bold text-slate-900 dark:text-white text-base">
                WebScore <span className="text-indigo-500 dark:text-indigo-400">AI</span>
              </span>
            </div>
            <p className="text-sm text-slate-600 dark:text-slate-400 max-w-md leading-relaxed">
              Analyze. Score. Improve. Evidence-backed website diagnostics combining Playwright rendering,
              Core Web Vitals, SEO auditing, axe-core accessibility checks, and AI vision insights.
            </p>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-900 dark:text-slate-200 mb-3">
              Platform
            </h4>
            <ul className="space-y-2 text-sm text-slate-600 dark:text-slate-400">
              <li><Link to="/" className="hover:text-indigo-500 transition-colors">Website Scanner</Link></li>
              <li><Link to="/history" className="hover:text-indigo-500 transition-colors">Scan History</Link></li>
              <li><a href="/#features" className="hover:text-indigo-500 transition-colors">Analyzers</a></li>
              <li><a href="/#faq" className="hover:text-indigo-500 transition-colors">FAQ</a></li>
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-900 dark:text-slate-200 mb-3">
              Methodology
            </h4>
            <ul className="space-y-2 text-sm text-slate-600 dark:text-slate-400">
              <li>UI/UX Design: 25%</li>
              <li>Performance: 25%</li>
              <li>Mobile Responsiveness: 20%</li>
              <li>SEO &amp; Accessibility: 15% each</li>
            </ul>
          </div>
        </div>

        <div className="mt-10 pt-6 border-t border-slate-200 dark:border-slate-800/70 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500 dark:text-slate-400">
          <p>&copy; {new Date().getFullYear()} WebScore AI. Built with real scanning engines and zero fabricated scores.</p>
          <p>Automated accessibility checks do not guarantee full WCAG compliance.</p>
        </div>
      </div>
    </footer>
  );
}
