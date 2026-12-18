import { useState } from 'react';
import { motion } from 'framer-motion';
import {
  Accessibility,
  ArrowRight,
  ChevronDown,
  Gauge,
  LayoutDashboard,
  Layers,
  Lock,
  SearchCheck,
  Smartphone,
  Sparkles,
  CheckCircle2,
  Eye,
  FileText,
  Zap,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Cell,
} from 'recharts';
import { UrlInputBar } from '../components/UrlInputBar';
import { ScoreRing } from '../components/ScoreRing';

const FEATURES = [
  {
    icon: Eye,
    title: 'AI UI/UX Vision Review',
    weight: '25% weight',
    desc: 'Vision-capable OpenAI analysis of real desktop & mobile screenshots for hierarchy, contrast, spacing, and typography.',
    accent: 'from-violet-500/15 to-indigo-500/10 text-violet-500 dark:text-violet-400',
  },
  {
    icon: Gauge,
    title: 'Performance & Core Web Vitals',
    weight: '25% weight',
    desc: 'Google PageSpeed Insights & Lighthouse lab metrics paired with CrUX real-user field data (including INP when available).',
    accent: 'from-blue-500/15 to-cyan-500/10 text-blue-500 dark:text-blue-400',
  },
  {
    icon: Smartphone,
    title: 'Mobile Responsiveness',
    weight: '20% weight',
    desc: 'Multi-viewport Playwright rendering at 1440px, 1280px, 768px, 390px, and 320px checking overflow, tap targets, and scaling.',
    accent: 'from-emerald-500/15 to-teal-500/10 text-emerald-500 dark:text-emerald-400',
  },
  {
    icon: SearchCheck,
    title: 'Deep SEO Auditing',
    weight: '15% weight',
    desc: 'Inspects titles, descriptions, headings, alt tags, canonical URLs, robots.txt, sitemap.xml, Open Graph, JSON-LD, and broken links.',
    accent: 'from-amber-500/15 to-orange-500/10 text-amber-500 dark:text-amber-400',
  },
  {
    icon: Accessibility,
    title: 'axe-core Accessibility',
    weight: '15% weight',
    desc: 'Automated WCAG rule audits classifying Critical, Serious, Moderate, and Minor violations directly on the rendered DOM.',
    accent: 'from-rose-500/15 to-pink-500/10 text-rose-500 dark:text-rose-400',
  },
  {
    icon: FileText,
    title: 'Actionable PDF Reports',
    weight: 'Instant export',
    desc: 'Executive-ready PDF exports with embedded screenshots, score breakdowns, Core Web Vitals, and prioritized code fixes.',
    accent: 'from-indigo-500/15 to-blue-500/10 text-indigo-500 dark:text-indigo-400',
  },
];

const HOW_IT_WORKS = [
  {
    step: '01',
    title: 'Submit any public URL',
    desc: 'We validate syntax, DNS records, and SSRF security rules before connecting safely.',
    icon: Lock,
  },
  {
    step: '02',
    title: 'Live browser & audit scan',
    desc: 'Isolated Playwright Chromium renders 5 viewports, captures screenshots, runs axe-core, SEO, and speed checks.',
    icon: Layers,
  },
  {
    step: '03',
    title: 'AI synthesis & scoring',
    desc: 'Category detection, UI/UX vision review, deterministic weighted scoring, and code-level recommendations.',
    icon: Sparkles,
  },
  {
    step: '04',
    title: 'Explore & export report',
    desc: 'Inspect interactive charts, compare viewports, revisit scan history, and download your PDF report.',
    icon: LayoutDashboard,
  },
];

const BENEFITS = [
  {
    icon: ShieldCheck,
    title: 'Zero fabricated metrics',
    desc: 'If an AI key or CrUX field metric is unavailable, we say so explicitly rather than inventing a score.',
  },
  {
    icon: Zap,
    title: 'Prioritized engineering roadmap',
    desc: 'Every recommendation explains what is wrong, why it matters, user impact, and includes ready-to-use code.',
  },
  {
    icon: TrendingUp,
    title: 'Track improvements over time',
    desc: 'Every scan is saved to your database history so teams can re-scan after deploys and compare grades.',
  },
];

// Clearly labeled illustrative preview data (NEVER presented as an actual scan)
const SAMPLE_BAR_DATA = [
  { name: 'UI/UX', score: 88, color: '#8B5CF6' },
  { name: 'Speed', score: 81, color: '#3B82F6' },
  { name: 'Mobile', score: 94, color: '#10B981' },
  { name: 'SEO', score: 86, color: '#F59E0B' },
  { name: 'A11y', score: 79, color: '#EC4899' },
];

const FAQS = [
  {
    q: 'Are the scan results real or simulated?',
    a: 'Every scan runs against the real publicly accessible URL using Playwright Chromium, BeautifulSoup, local axe-core, and Google PageSpeed Insights / Lighthouse (with real browser timing fallback). We never fabricate results. If OpenAI Vision or CrUX field data is unavailable, that metric is clearly marked unavailable.',
  },
  {
    q: 'How is the Overall Score out of 100 calculated?',
    a: 'WebScore AI applies a deterministic weighted formula: UI/UX Design (25%), Performance (25%), Mobile Responsiveness (20%), SEO (15%), and Accessibility (15%). If a category cannot be scored (for instance, AI Vision when OPENAI_API_KEY is unset), we transparently display a partial score over the active weight rather than inventing a number.',
  },
  {
    q: 'Does passing axe-core mean my website is 100% WCAG compliant?',
    a: 'No. Automated accessibility testing with axe-core catches common barriers (typically 30–50% of WCAG issues). Full compliance always requires manual keyboard navigation and screen-reader testing.',
  },
  {
    q: 'What is the difference between lab data and field data?',
    a: 'Lab data (Lighthouse or Playwright Chromium) measures a single controlled page load. Field data (Chrome UX Report / CrUX via PageSpeed Insights) reflects real-world visitors over 28 days and is required for metrics like Interaction to Next Paint (INP).',
  },
  {
    q: 'How does WebScore AI protect against SSRF and internal network scanning?',
    a: 'All submitted URLs, redirects, link checks, and Playwright browser subresources are strictly validated. Localhost, private RFC1918 IP ranges, link-local metadata endpoints (169.254.169.254), and non-standard ports are blocked.',
  },
];

export function LandingPage() {
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  return (
    <div className="relative overflow-hidden">
      {/* Subtle hero backdrop */}
      <div className="absolute inset-x-0 top-0 h-[560px] ws-grid-bg pointer-events-none [mask-image:linear-gradient(to_bottom,white,transparent)]" />
      <div className="absolute top-[-120px] left-1/2 -translate-x-1/2 w-[780px] h-[420px] rounded-full bg-indigo-600/15 dark:bg-indigo-500/15 blur-3xl pointer-events-none" />

      {/* HERO */}
      <section className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-16 sm:pt-24 pb-16 text-center">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-medium bg-indigo-50 text-indigo-700 border border-indigo-200/80 dark:bg-indigo-500/10 dark:text-indigo-300 dark:border-indigo-500/25 mb-6"
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>WebScore AI &bull; Analyze. Score. Improve.</span>
        </motion.div>

        <motion.h1
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.05 }}
          className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-slate-900 dark:text-white max-w-4xl mx-auto leading-[1.1]"
        >
          Your Website.{' '}
          <span className="bg-gradient-to-r from-indigo-500 via-violet-500 to-blue-500 bg-clip-text text-transparent">
            Analyzed by AI.
          </span>{' '}
          Improved by Intelligence.
        </motion.h1>

        <motion.p
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.12 }}
          className="mt-6 text-base sm:text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto leading-relaxed"
        >
          Analyze website design, speed, SEO, mobile responsiveness and accessibility with AI-powered insights.
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.18 }}
          className="mt-10"
        >
          <UrlInputBar size="lg" />
          <div className="mt-4 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs text-slate-500 dark:text-slate-400">
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" /> 5 viewport screenshots
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" /> Real axe-core &amp; SEO audits
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" /> Downloadable PDF report
            </span>
          </div>
        </motion.div>

        {/* SAMPLE DASHBOARD PREVIEW (explicitly labeled illustrative preview) */}
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.25 }}
          className="mt-16 ws-surface overflow-hidden text-left shadow-2xl shadow-slate-900/10 dark:shadow-black/40"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 border-b border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-navy-850/90">
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-400/80" />
              <span className="w-2.5 h-2.5 rounded-full bg-amber-400/80" />
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-400/80" />
              <span className="ml-2 text-xs font-mono text-slate-500 dark:text-slate-400">
                webscore.ai/results/sample-preview
              </span>
            </div>
            <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300 border border-amber-200 dark:border-amber-500/30">
              Sample Preview &mdash; Illustrative Layout Only
            </span>
          </div>

          <div className="p-6 sm:p-8 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-4 flex flex-col items-center justify-center p-5 ws-surface-muted">
              <ScoreRing score={86} grade="A" label="Illustrative Score" />
              <div className="mt-4 text-center">
                <div className="text-sm font-semibold text-slate-900 dark:text-white">
                  Example SaaS Platform
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Category: SaaS &bull; Full weighted breakdown
                </div>
              </div>
            </div>

            <div className="lg:col-span-8 space-y-5">
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                {SAMPLE_BAR_DATA.map((item) => (
                  <div key={item.name} className="ws-surface-muted p-3">
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">{item.name}</div>
                    <div className="text-xl font-bold text-slate-900 dark:text-white mt-0.5">
                      {item.score}
                      <span className="text-xs font-normal text-slate-400">/100</span>
                    </div>
                  </div>
                ))}
              </div>

              <div className="h-44 ws-surface-muted p-3">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={SAMPLE_BAR_DATA} margin={{ top: 8, right: 12, left: -24, bottom: 0 }}>
                    <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 12 }} axisLine={false} tickLine={false} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#94A3B8', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip
                      cursor={{ fill: 'rgba(99,102,241,0.08)' }}
                      contentStyle={{
                        backgroundColor: '#0E162B',
                        border: '1px solid #334155',
                        borderRadius: '10px',
                        color: '#F8FAFC',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="score" radius={[6, 6, 0, 0]} maxBarSize={48}>
                      {SAMPLE_BAR_DATA.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </motion.div>
      </section>

      {/* FEATURES */}
      <section id="features" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <span className="text-xs font-semibold uppercase tracking-widest text-indigo-500 dark:text-indigo-400">
            Comprehensive Analysis
          </span>
          <h2 className="mt-2 text-3xl sm:text-4xl font-bold tracking-tight text-slate-900 dark:text-white">
            Five core pillars. One honest score.
          </h2>
          <p className="mt-3 text-slate-600 dark:text-slate-400">
            Every category is grounded in real browser measurements, open standards, and transparent weights.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURES.map((f) => {
            const Icon = f.icon;
            return (
              <div
                key={f.title}
                className="ws-surface p-6 hover:border-indigo-400/50 dark:hover:border-indigo-500/40 transition-colors group"
              >
                <div className="flex items-center justify-between mb-4">
                  <div className={`w-11 h-11 rounded-xl bg-gradient-to-br flex items-center justify-center ${f.accent}`}>
                    <Icon className="w-5 h-5" />
                  </div>
                  <span className="text-[11px] font-medium px-2.5 py-1 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {f.weight}
                  </span>
                </div>
                <h3 className="text-lg font-semibold text-slate-900 dark:text-white group-hover:text-indigo-500 dark:group-hover:text-indigo-400 transition-colors">
                  {f.title}
                </h3>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section id="how-it-works" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="ws-surface p-8 sm:p-12">
          <div className="max-w-2xl mb-10">
            <span className="text-xs font-semibold uppercase tracking-widest text-indigo-500 dark:text-indigo-400">
              How It Works
            </span>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
              From URL to executive audit in under a minute.
            </h2>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {HOW_IT_WORKS.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.step} className="ws-surface-muted p-5">
                  <div className="flex items-center justify-between mb-4">
                    <span className="text-xs font-mono font-semibold text-indigo-500 dark:text-indigo-400">
                      STEP {item.step}
                    </span>
                    <Icon className="w-4 h-4 text-slate-400" />
                  </div>
                  <h3 className="font-semibold text-slate-900 dark:text-white">{item.title}</h3>
                  <p className="mt-2 text-xs text-slate-600 dark:text-slate-400 leading-relaxed">{item.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* BENEFITS */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {BENEFITS.map((b) => {
            const Icon = b.icon;
            return (
              <div key={b.title} className="p-6 rounded-2xl border border-slate-200/70 dark:border-slate-800/70 bg-slate-50/50 dark:bg-navy-900/40">
                <div className="w-10 h-10 rounded-lg bg-indigo-500/10 text-indigo-500 dark:text-indigo-400 flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-semibold text-slate-900 dark:text-white">{b.title}</h3>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{b.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        <div className="text-center mb-10">
          <span className="text-xs font-semibold uppercase tracking-widest text-indigo-500 dark:text-indigo-400">
            FAQ
          </span>
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
            Frequently Asked Questions
          </h2>
        </div>

        <div className="space-y-3">
          {FAQS.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div key={item.q} className="ws-surface overflow-hidden">
                <button
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  className="w-full px-5 py-4 flex items-center justify-between text-left gap-4"
                >
                  <span className="font-medium text-sm sm:text-base text-slate-900 dark:text-white">
                    {item.q}
                  </span>
                  <ChevronDown
                    className={`w-4 h-4 text-slate-400 shrink-0 transition-transform ${
                      isOpen ? 'rotate-180 text-indigo-500' : ''
                    }`}
                  />
                </button>
                {isOpen && (
                  <div className="px-5 pb-4 text-sm text-slate-600 dark:text-slate-400 leading-relaxed border-t border-slate-100 dark:border-slate-800/70 pt-3">
                    {item.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* BOTTOM CTA */}
      <section className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 pt-6">
        <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-indigo-600 via-violet-600 to-blue-700 p-8 sm:p-12 text-center text-white shadow-2xl shadow-indigo-600/20">
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">
            Ready to score your website?
          </h2>
          <p className="mt-2 text-indigo-100 text-sm sm:text-base max-w-xl mx-auto">
            Run a real, end-to-end technical and UX audit and download a shareable PDF report.
          </p>
          <a
            href="#"
            onClick={(e) => {
              e.preventDefault();
              window.scrollTo({ top: 0, behavior: 'smooth' });
            }}
            className="mt-6 inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-white text-indigo-700 font-semibold text-sm hover:bg-indigo-50 transition-colors shadow-lg"
          >
            Analyze a Website <ArrowRight className="w-4 h-4" />
          </a>
        </div>
      </section>
    </div>
  );
}
