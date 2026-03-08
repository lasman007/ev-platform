'use client';

import { ReactNode } from 'react';
import clsx from 'clsx';

// ─── Status Configuration ───

export const STATUS_CONFIG: Record<string, { color: string; bg: string; label: string }> = {
  available:      { color: '#22c55e', bg: 'bg-green-500/10', label: 'Available' },
  assigned:       { color: '#8b5cf6', bg: 'bg-violet-500/10', label: 'Assigned' },
  in_service:     { color: '#3b82f6', bg: 'bg-blue-500/10',  label: 'In Service' },
  charging:       { color: '#eab308', bg: 'bg-yellow-500/10', label: 'Charging' },
  maintenance:    { color: '#f97316', bg: 'bg-orange-500/10', label: 'Maintenance' },
  out_of_service: { color: '#ef4444', bg: 'bg-red-500/10',   label: 'Out of Service' },
  retired:        { color: '#6b7280', bg: 'bg-gray-500/10',  label: 'Retired' },
  active:         { color: '#22c55e', bg: 'bg-green-500/10', label: 'Active' },
  pending:        { color: '#eab308', bg: 'bg-yellow-500/10', label: 'Pending' },
  suspended:      { color: '#ef4444', bg: 'bg-red-500/10',   label: 'Suspended' },
  inactive:       { color: '#6b7280', bg: 'bg-gray-500/10',  label: 'Inactive' },
  terminated:     { color: '#dc2626', bg: 'bg-red-500/10',   label: 'Terminated' },
};

// ─── Status Badge ───

export function StatusBadge({ status }: { status: string }) {
  const cfg = STATUS_CONFIG[status] || { color: '#6b7280', bg: 'bg-gray-500/10', label: status };
  return (
    <span
      className={clsx('inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium', cfg.bg)}
      style={{ color: cfg.color, border: `1px solid ${cfg.color}22` }}
    >
      <span className="w-1.5 h-1.5 rounded-full" style={{ background: cfg.color }} />
      {cfg.label}
    </span>
  );
}

// ─── SoC Bar ───

export function SocBar({ value, showLabel = true }: { value: number | null; showLabel?: boolean }) {
  if (value === null) return <span className="text-xs text-slate-600">—</span>;
  const color = value > 60 ? '#22c55e' : value > 30 ? '#eab308' : '#ef4444';
  return (
    <div className="flex items-center gap-2">
      <div className="w-16 h-1.5 rounded-full bg-slate-800 overflow-hidden">
        <div className="h-full rounded-full transition-all duration-500" style={{ width: `${value}%`, background: color }} />
      </div>
      {showLabel && <span className="text-xs font-mono font-medium" style={{ color }}>{value}%</span>}
    </div>
  );
}

// ─── KPI Card ───

export function KPICard({
  title, value, subtitle, icon, accentColor = '#3b82f6',
}: {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: ReactNode;
  accentColor?: string;
}) {
  return (
    <div className="relative overflow-hidden rounded-xl border border-surface-3 bg-surface-2 p-5 transition-all hover:border-surface-4">
      <div className="absolute -top-6 -right-6 w-24 h-24 rounded-full opacity-[0.04]" style={{ background: accentColor }} />
      <div className="flex items-start justify-between">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-slate-500 mb-1.5">{title}</p>
          <p className="text-3xl font-bold font-display tracking-tight text-slate-100">{value}</p>
          {subtitle && <p className="text-xs mt-1 font-medium" style={{ color: accentColor }}>{subtitle}</p>}
        </div>
        {icon && <div className="text-xl opacity-30">{icon}</div>}
      </div>
    </div>
  );
}

// ─── Loading Skeleton ───

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={clsx('animate-pulse bg-surface-3 rounded', className)} />;
}

export function TableSkeleton({ rows = 5, cols = 6 }: { rows?: number; cols?: number }) {
  return (
    <div className="space-y-2">
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} className="flex gap-4 px-4 py-3">
          {Array.from({ length: cols }).map((_, c) => (
            <Skeleton key={c} className="h-4 flex-1" />
          ))}
        </div>
      ))}
    </div>
  );
}

// ─── Empty State ───

export function EmptyState({ message, icon }: { message: string; icon?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <div className="text-4xl mb-3 opacity-30">{icon || '📋'}</div>
      <p className="text-sm text-slate-500">{message}</p>
    </div>
  );
}

// ─── Error State ───

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <div className="text-4xl mb-3">⚠️</div>
      <p className="text-sm text-red-400 mb-3">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="text-xs font-medium text-blue-400 hover:text-blue-300 transition-colors">
          Try again
        </button>
      )}
    </div>
  );
}

// ─── Modal ───

export function Modal({
  open, onClose, title, children, width = 'max-w-lg',
}: {
  open: boolean; onClose: () => void; title: string; children: ReactNode; width?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div className={clsx('relative bg-surface-2 border border-surface-3 rounded-2xl p-6 shadow-2xl', width, 'animate-fade-in')}>
        <div className="flex items-center justify-between mb-5">
          <h2 className="text-lg font-semibold font-display">{title}</h2>
          <button onClick={onClose} className="text-slate-500 hover:text-slate-300 transition-colors text-xl">&times;</button>
        </div>
        {children}
      </div>
    </div>
  );
}

// ─── Input ───

export function Input({
  label, error, ...props
}: { label?: string; error?: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div className="space-y-1.5">
      {label && <label className="block text-xs font-medium text-slate-400">{label}</label>}
      <input
        {...props}
        className={clsx(
          'w-full rounded-lg border bg-surface-1 px-3 py-2.5 text-sm text-slate-200 outline-none transition-all',
          'placeholder:text-slate-600 focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/20',
          error ? 'border-red-500/50' : 'border-surface-3',
          props.className,
        )}
      />
      {error && <p className="text-xs text-red-400">{error}</p>}
    </div>
  );
}

// ─── Select ───

export function Select({
  label, options, error, ...props
}: {
  label?: string; options: { value: string; label: string }[]; error?: string;
} & React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <div className="space-y-1.5">
      {label && <label className="block text-xs font-medium text-slate-400">{label}</label>}
      <select
        {...props}
        className={clsx(
          'w-full rounded-lg border bg-surface-1 px-3 py-2.5 text-sm text-slate-200 outline-none transition-all',
          'focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/20',
          error ? 'border-red-500/50' : 'border-surface-3',
          props.className,
        )}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </div>
  );
}

// ─── Button ───

export function Button({
  variant = 'primary', size = 'md', children, className, ...props
}: {
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
  size?: 'sm' | 'md';
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const base = 'inline-flex items-center justify-center gap-2 font-medium rounded-lg transition-all disabled:opacity-50';
  const sizes = { sm: 'px-3 py-1.5 text-xs', md: 'px-4 py-2.5 text-sm' };
  const variants = {
    primary: 'bg-blue-600 text-white hover:bg-blue-500 active:bg-blue-700',
    secondary: 'bg-surface-3 text-slate-200 hover:bg-surface-4 border border-surface-4',
    danger: 'bg-red-600/20 text-red-400 hover:bg-red-600/30 border border-red-500/20',
    ghost: 'text-slate-400 hover:text-slate-200 hover:bg-surface-3',
  };
  return (
    <button className={clsx(base, sizes[size], variants[variant], className)} {...props}>
      {children}
    </button>
  );
}
