'use client';

import { ReactNode, useState } from 'react';
import { usePathname } from 'next/navigation';
import Link from 'next/link';
import clsx from 'clsx';
import { useAuth } from '@/lib/auth-context';

const NAV_ITEMS = [
  { href: '/dashboard', label: 'Overview', icon: '◫' },
  { href: '/trips', label: 'Trips', icon: '🛣' },
  { href: '/vehicles', label: 'Vehicles', icon: '⚡' },
  { href: '/drivers', label: 'Drivers', icon: '👤' },
  { href: '/assignments', label: 'Assignments', icon: '🔗' },
  { href: '/tracking', label: 'Live Map', icon: '◎' },
];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden bg-surface-0">
      {/* Sidebar */}
      <aside
        className={clsx(
          'flex flex-col border-r border-surface-3 bg-surface-1 transition-all duration-300',
          collapsed ? 'w-16' : 'w-56'
        )}
      >
        {/* Logo */}
        <div className="flex items-center gap-3 px-4 h-14 border-b border-surface-3 shrink-0">
          <div className="w-8 h-8 rounded-lg flex items-center justify-center text-sm font-bold shrink-0"
            style={{ background: 'linear-gradient(135deg, #16b364, #22d3ee)' }}>
            ⚡
          </div>
          {!collapsed && (
            <div className="overflow-hidden">
              <div className="text-sm font-bold font-display tracking-tight text-slate-100 whitespace-nowrap">EV Fleet</div>
              <div className="text-[10px] text-slate-500 whitespace-nowrap">Command Center</div>
            </div>
          )}
        </div>

        {/* Nav */}
        <nav className="flex-1 py-3 px-2 space-y-0.5 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const isActive = pathname === item.href || pathname?.startsWith(item.href + '/');
            return (
              <Link key={item.href} href={item.href}>
                <div
                  className={clsx(
                    'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all',
                    isActive
                      ? 'bg-blue-600/15 text-blue-400 border border-blue-500/20'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-surface-3 border border-transparent'
                  )}
                >
                  <span className="text-base shrink-0 w-5 text-center">{item.icon}</span>
                  {!collapsed && <span className="whitespace-nowrap">{item.label}</span>}
                </div>
              </Link>
            );
          })}
          
          {user?.role === 'admin' && (
            <>
              <div className="pt-3 pb-1 px-3">
                <span className="text-[10px] font-semibold uppercase tracking-widest text-slate-600">User Account</span>
              </div>
              <Link href="/administrators">
                <div className={clsx('flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all',
                  pathname?.startsWith('/administrators')
                    ? 'bg-blue-600/15 text-blue-400 border border-blue-500/20'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-surface-3 border border-transparent'
                )}>
                  <span className="text-base shrink-0 w-5 text-center">🔑</span>
                  {!collapsed && <span className="whitespace-nowrap">Administrators</span>}
                </div>
              </Link>
            </>
          )}
        </nav>

        {/* Collapse toggle */}
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="mx-2 mb-2 px-3 py-2 rounded-lg text-xs text-slate-500 hover:text-slate-300 hover:bg-surface-3 transition-all"
        >
          {collapsed ? '→' : '← Collapse'}
        </button>

        {/* User */}
        <div className="border-t border-surface-3 p-3">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-full bg-surface-4 flex items-center justify-center text-xs font-bold text-slate-300 shrink-0">
              {user?.full_name?.charAt(0) || '?'}
            </div>
            {!collapsed && (
              <div className="flex-1 min-w-0">
                <div className="text-xs font-medium text-slate-300 truncate">{user?.full_name}</div>
                <div className="text-[10px] text-slate-500 truncate">{user?.role?.replace('_', ' ')}</div>
              </div>
            )}
          </div>
          {!collapsed && (
            <button
              onClick={logout}
              className="w-full mt-2 text-xs text-slate-500 hover:text-red-400 transition-colors text-left px-9"
            >
              Sign out
            </button>
          )}
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto">
        {children}
      </main>
    </div>
  );
}

// ─── Page Header ───

export function PageHeader({
  title, subtitle, actions,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex items-center justify-between px-6 py-4 border-b border-surface-3 bg-surface-1/50 backdrop-blur-md sticky top-0 z-30">
      <div>
        <h1 className="text-lg font-bold font-display tracking-tight text-slate-100">{title}</h1>
        {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}
