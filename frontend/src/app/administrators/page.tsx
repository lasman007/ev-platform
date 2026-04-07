'use client';

import { useState, useCallback } from 'react';
import { users as api, User } from '@/lib/api';
import { useApiData } from '@/hooks/use-api-data';
import { PageHeader } from '@/components/layout/app-shell';
import {
  StatusBadge, Button, Input, Select, Modal,
  TableSkeleton, EmptyState, ErrorState,
} from '@/components/ui/shared';
import toast from 'react-hot-toast';

const ROLE_OPTIONS = [
  { value: '', label: 'All Roles' },
  { value: 'admin', label: 'Admin' },
  { value: 'fleet_manager', label: 'Fleet Manager' },
  { value: 'supervisor', label: 'Supervisor' },
  /*{ value: 'viewer', label: 'Viewer' },*/
];

export default function AdministratorsPage() {
  const [page, setPage] = useState(0);
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [editUser, setEditUser] = useState<User | null>(null);
  const pageSize = 20;

  const { data, loading, error, refetch } = useApiData(
    useCallback(() => api.list({ skip: page * pageSize, limit: pageSize }), [page])
  );

  const handleDeactivate = async (u: User) => {
    try {
      await api.update(u.id, { is_active: false } as any);
      toast.success('User deactivated');
      refetch();
    } catch (err: any) {
      toast.error(err.body || 'Failed to deactivate');
    }
  };

  const handleActivate = async (u: User) => {
    try {
      await api.update(u.id, { is_active: true } as any);
      toast.success('User activated');
      refetch();
    } catch (err: any) {
      toast.error(err.body || 'Failed to activate');
    }
  };

  const ADMIN_ROLES = ['admin', 'fleet_manager', 'supervisor'];

  const filtered = (data?.users ?? []).filter((u) => {
    if (!ADMIN_ROLES.includes(u.role)) return false;
    const q = search.toLowerCase();
    const matchesSearch = !search || u.full_name.toLowerCase().includes(q) || (u.phone ?? '').includes(q);
    const matchesRole = !roleFilter || u.role === roleFilter;
    return matchesSearch && matchesRole;
  });

  return (
    <div>
      <PageHeader
        title="Administrators"
        subtitle={data ? `${data.total} users registered` : undefined}
        actions={<Button onClick={() => setShowCreate(true)}>+ Add User</Button>}
      />

      {/* Filters */}
      <div className="px-6 py-3 flex items-center gap-3 border-b border-surface-3">
        <input
          type="text"
          placeholder="Search name or phone..."
          value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(0); }}
          className="w-72 rounded-lg border border-surface-3 bg-surface-1 px-3 py-2 text-sm text-slate-200 outline-none placeholder:text-slate-600 focus:border-blue-500/50"
        />
        <select
          value={roleFilter}
          onChange={(e) => { setRoleFilter(e.target.value); setPage(0); }}
          className="rounded-lg border border-surface-3 bg-surface-1 px-3 py-2 text-sm text-slate-200 outline-none"
        >
          {ROLE_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      </div>

      <div className="p-6">
        {error ? (
          <ErrorState message={error} onRetry={refetch} />
        ) : loading ? (
          <TableSkeleton rows={8} cols={6} />
        ) : !filtered.length ? (
          <EmptyState message="No users found" icon="👥" />
        ) : (
          <>
            <div className="rounded-xl border border-surface-3 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="bg-surface-2">
                      {['Name', 'Email', 'Phone', 'Role', 'Status', 'Created', 'Actions'].map((h) => (
                        <th key={h} className="px-4 py-3 text-left font-medium text-[11px] uppercase tracking-wider text-slate-500 border-b border-surface-3">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((u) => (
                      <tr key={u.id} className="border-b border-surface-3/50 hover:bg-surface-2/50 transition-colors">
                        <td className="px-4 py-3 font-medium text-slate-200">{u.full_name}</td>
                        <td className="px-4 py-3 text-slate-400 font-mono">{u.email}</td>
                        <td className="px-4 py-3 text-slate-400 font-mono">{u.phone || '—'}</td>
                        <td className="px-4 py-3">
                          <span className="px-2 py-0.5 rounded text-xs capitalize bg-surface-3 text-slate-300">
                            {u.role.replace('_', ' ')}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={u.is_active ? 'active' : 'inactive'} />
                        </td>
                        <td className="px-4 py-3 text-slate-500 font-mono">
                          {new Date(u.created_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex gap-1">
                            <Button variant="ghost" size="sm" onClick={() => setEditUser(u)}>Edit</Button>
                            {u.is_active ? (
                              <Button variant="ghost" size="sm" onClick={() => handleDeactivate(u)} className="!text-red-400">Deactivate</Button>
                            ) : (
                              <Button variant="ghost" size="sm" onClick={() => handleActivate(u)} className="!text-green-400">Activate</Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="flex items-center justify-between mt-4">
              <span className="text-xs text-slate-500">
                Showing {page * pageSize + 1}–{Math.min((page + 1) * pageSize, filtered.length)} of {filtered.length}
              </span>
              <div className="flex gap-2">
                <Button variant="secondary" size="sm" onClick={() => setPage(Math.max(0, page - 1))} disabled={page === 0}>Previous</Button>
                <Button variant="secondary" size="sm" onClick={() => setPage(page + 1)} disabled={(page + 1) * pageSize >= filtered.length}>Next</Button>
              </div>
            </div>
          </>
        )}
      </div>

      <CreateUserModal open={showCreate} onClose={() => setShowCreate(false)} onCreated={() => { setShowCreate(false); refetch(); }} />
      {editUser && (
        <EditUserModal user={editUser} onClose={() => setEditUser(null)} onUpdated={() => { setEditUser(null); refetch(); }} />
      )}
    </div>
  );
}

// ─── Create User Modal ───
function CreateUserModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({ email: '', full_name: '', phone: '', password: '', role: '' });
  const [showPassword, setShowPassword] = useState(false);
  const [saving, setSaving] = useState(false);
  const set = (field: string, value: string) => setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async () => {
    setSaving(true);
    try {
      await api.create(form);
      toast.success('User created');
      onCreated();
    } catch (err: any) {
      toast.error(err.body || 'Failed to create user');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title="Add New User">
      <div className="grid grid-cols-2 gap-4">
        <Input label="Full Name" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} placeholder="Adaeze Obi" />
        <Input label="Email" value={form.email} onChange={(e) => set('email', e.target.value)} placeholder="user@company.com" />
        <Input label="Phone" value={form.phone} onChange={(e) => set('phone', e.target.value)} placeholder="+2348012345678" />

        {/* Password with eye toggle */}
        <div className="space-y-1.5">
          <label className="block text-xs font-medium text-slate-400">Password</label>
          <div className="relative">
            <input
              type={showPassword ? 'text' : 'password'}
              value={form.password}
              onChange={(e) => set('password', e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-lg border border-surface-3 bg-surface-1 px-3 py-2.5 pr-10 text-sm text-slate-200 outline-none transition-all placeholder:text-slate-600 focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/20"
            />
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-500 hover:text-slate-300 transition-colors"
              tabIndex={-1}
            >
              {showPassword ? (
                // Eye-off icon
                <svg xmlns="http://www.w3.org/2000/svg" className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>
                  <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>
                  <line x1="1" y1="1" x2="23" y2="23"/>
                </svg>
              ) : (
                // Eye icon
                <svg xmlns="http://www.w3.org/2000/svg" className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                  <circle cx="12" cy="12" r="3"/>
                </svg>
              )}
            </button>
          </div>
        </div>

        <Select label="Role" value={form.role} onChange={(e) => set('role', e.target.value)}
          options={ROLE_OPTIONS.filter(o => o.value !== '')}
        />
      </div>
      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button onClick={handleSubmit} disabled={saving || !form.email || !form.full_name || !form.password || !form.role}>
          {saving ? 'Creating...' : 'Create User'}
        </Button>
      </div>
    </Modal>
  );
}

// ─── Edit User Modal ───
function EditUserModal({ user, onClose, onUpdated }: { user: User; onClose: () => void; onUpdated: () => void }) {
  const [form, setForm] = useState({ full_name: user.full_name, phone: user.phone || '', role: user.role });
  const [saving, setSaving] = useState(false);
  const set = (field: string, value: string) => setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async () => {
    setSaving(true);
    try {
      await api.update(user.id, form as any);
      toast.success('User updated');
      onUpdated();
    } catch (err: any) {
      toast.error(err.body || 'Failed to update user');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={`Edit ${user.full_name}`}>
      <div className="space-y-4">
        <div className="text-xs text-slate-500 bg-surface-1 rounded-lg p-3">
          <span>Email: <span className="text-slate-300 font-mono">{user.email}</span></span>
        </div>
        <Input label="Full Name" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} />
        <Input label="Phone" value={form.phone} onChange={(e) => set('phone', e.target.value)} />
        <Select label="Role" value={form.role} onChange={(e) => set('role', e.target.value)}
          options={ROLE_OPTIONS.filter(o => o.value !== '')}
        />
      </div>
      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button onClick={handleSubmit} disabled={saving}>{saving ? 'Saving...' : 'Save Changes'}</Button>
      </div>
    </Modal>
  );
}