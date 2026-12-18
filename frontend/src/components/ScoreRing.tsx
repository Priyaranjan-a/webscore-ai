import { motion } from 'framer-motion';

interface ScoreRingProps {
  score: number | null;
  size?: number;
  strokeWidth?: number;
  label?: string;
  grade?: string;
  sublabel?: string;
}

export function getScoreColor(score: number | null): string {
  if (score === null) return '#64748B';
  if (score >= 85) return '#10B981';
  if (score >= 70) return '#6366F1';
  if (score >= 55) return '#F59E0B';
  return '#EF4444';
}

export function getScoreTextClass(score: number | null): string {
  if (score === null) return 'text-slate-400';
  if (score >= 85) return 'text-emerald-500 dark:text-emerald-400';
  if (score >= 70) return 'text-indigo-500 dark:text-indigo-400';
  if (score >= 55) return 'text-amber-500 dark:text-amber-400';
  return 'text-rose-500 dark:text-rose-400';
}

export function ScoreRing({
  score,
  size = 156,
  strokeWidth = 12,
  label,
  grade,
  sublabel,
}: ScoreRingProps) {
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const pct = score !== null ? Math.max(0, Math.min(100, score)) : 0;
  const offset = circumference - (pct / 100) * circumference;
  const color = getScoreColor(score);

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="currentColor"
          strokeWidth={strokeWidth}
          className="text-slate-200 dark:text-slate-800"
        />
        {score !== null && (
          <motion.circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={color}
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            initial={{ strokeDashoffset: circumference }}
            animate={{ strokeDashoffset: offset }}
            transition={{ duration: 1.0, ease: 'easeOut' }}
          />
        )}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center px-2">
        <div className={`font-bold tracking-tight ${size >= 140 ? 'text-4xl' : 'text-xl'} text-slate-900 dark:text-white`}>
          {score !== null ? Math.round(score) : 'N/A'}
        </div>
        {grade && score !== null && (
          <div className="text-xs font-semibold px-2 py-0.5 rounded-full mt-0.5" style={{ backgroundColor: `${color}22`, color }}>
            Grade {grade}
          </div>
        )}
        {label && (
          <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400 mt-0.5">{label}</div>
        )}
        {sublabel && (
          <div className="text-[10px] text-slate-400 dark:text-slate-500">{sublabel}</div>
        )}
      </div>
    </div>
  );
}
