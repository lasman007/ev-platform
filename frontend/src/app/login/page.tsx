'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Eye, EyeOff } from 'lucide-react';
import { useAuth } from '@/lib/auth-context';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const { login } = useAuth();
  const router = useRouter();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(email, password);
      router.push('/dashboard');
    } catch (err: any) {
      setError('Invalid email or password');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface-0 relative overflow-hidden">
      {/* Background effects */}
      <div className="absolute inset-0 opacity-[0.03]"
        style={{
          backgroundImage: `radial-gradient(circle at 25% 25%, #22d3ee 0%, transparent 50%),
                           radial-gradient(circle at 75% 75%, #16b364 0%, transparent 50%)`,
        }}
      />
      <div className="absolute inset-0" style={{
        backgroundImage: `linear-gradient(rgba(30,41,59,0.3) 1px, transparent 1px),
                         linear-gradient(90deg, rgba(30,41,59,0.3) 1px, transparent 1px)`,
        backgroundSize: '60px 60px',
      }} />

      <div className="relative w-full max-w-sm mx-4">
        {/* Logo */}
        <div className="text-center mb-8">
          <div className="w-14 h-14 rounded-2xl mx-auto mb-4 flex items-center justify-center text-2xl font-bold"
            style={{ background: 'linear-gradient(135deg, #16b364, #22d3ee)' }}>
            ⚡
          </div>
          <h1 className="text-2xl font-bold font-display tracking-tight text-slate-100">EV Fleet Command</h1>
          <p className="text-sm text-slate-500 mt-1">Sign in to your dashboard</p>
        </div>

        {/* Form */}
        <div className="bg-surface-2 border border-surface-3 rounded-2xl p-6 shadow-2xl">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-400">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@evfleet.ng"
                required
                className="w-full rounded-lg border border-surface-3 bg-surface-1 px-3 py-2.5 text-sm text-slate-200 outline-none transition-all placeholder:text-slate-600 focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/20"
              />
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-400">Password</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                  className="w-full rounded-lg border border-surface-3 bg-surface-1 px-3 py-2.5 pr-10 text-sm text-slate-200 outline-none transition-all placeholder:text-slate-600 focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/20"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-500 hover:text-slate-300 transition-colors"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {error && (
              <div className="bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2 text-xs text-red-400">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-blue-600 text-white rounded-lg py-2.5 text-sm font-semibold hover:bg-blue-500 transition-all disabled:opacity-50">
              {loading ? 'Signing in...' : 'Sign in'}
            </button>
          </form>

          <div className="mt-5 pt-4 border-t border-surface-3">
            <p className="text-[11px] text-slate-600 text-center">Demo credentials</p>
            <div className="mt-2 space-y-1 text-[11px] text-slate-500 font-mono">
              <div className="flex justify-between px-2 py-1 rounded bg-surface-1">
                <span>Admin</span>
                <span>admin@evfleet.ng / admin123</span>
              </div>
              <div className="flex justify-between px-2 py-1 rounded bg-surface-1">
                <span>Fleet Mgr</span>
                <span>fleet@evfleet.ng / fleet123</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
