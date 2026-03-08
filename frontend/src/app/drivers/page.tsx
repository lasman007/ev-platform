'use client';

import { useState, useCallback } from 'react';
import { drivers as api, Driver } from '@/lib/api';
import { useApiData } from '@/hooks/use-api-data';
import { PageHeader } from '@/components/layout/app-shell';
import {
  StatusBadge, Button, Input, Select, Modal,
  TableSkeleton, EmptyState, ErrorState,
} from '@/components/ui/shared';
import toast from 'react-hot-toast';

const STATUS_OPTIONS = [
  { value: '', label: 'All Statuses' },
  { value: 'active', label: 'Active' },
  { value: 'pending', label: 'Pending' },
  { value: 'suspended', label: 'Suspended' },
  { value: 'inactive', label: 'Inactive' },
];

export default function DriversPage() {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(0);
  const [showCreate, setShowCreate] = useState(false);
  const [editDriver, setEditDriver] = useState<Driver | null>(null);
  const pageSize = 20;

  const { data, loading, error, refetch } = useApiData(
    useCallback(
      () => api.list({ skip: page * pageSize, limit: pageSize, status: statusFilter || undefined, search: search || undefined }),
      [page, statusFilter, search]
    )
  );

  const handleActivate = async (id: number) => {
    try {
      await api.activate(id);
      toast.success('Driver activated');
      refetch();
    } catch (err: any) {
      toast.error(err.body || 'Failed to activate');
    }
  };

  const handleSuspend = async (id: number) => {
    try {
      await api.suspend(id);
      toast.success('Driver suspended');
      refetch();
    } catch (err: any) {
      toast.error(err.body || 'Failed to suspend');
    }
  };

  return (
    <div>
      <PageHeader
        title="Drivers"
        subtitle={data ? `${data.total} drivers registered` : undefined}
        actions={<Button onClick={() => setShowCreate(true)}>+ Onboard Driver</Button>}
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
          value={statusFilter}
          onChange={(e) => { setStatusFilter(e.target.value); setPage(0); }}
          className="rounded-lg border border-surface-3 bg-surface-1 px-3 py-2 text-sm text-slate-200 outline-none"
        >
          {STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      </div>

      {/* Table */}
      <div className="p-6">
        {error ? (
          <ErrorState message={error} onRetry={refetch} />
        ) : loading ? (
          <TableSkeleton rows={8} cols={8} />
        ) : !data?.drivers.length ? (
          <EmptyState message="No drivers found" icon="👤" />
        ) : (
          <>
            <div className="rounded-xl border border-surface-3 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="bg-surface-2">
                      {['Name', 'Phone', 'Status', 'Rating', 'Trips', 'Credit', 'Contract', 'License Exp', 'Actions'].map((h) => (
                        <th key={h} className="px-4 py-3 text-left font-medium text-[11px] uppercase tracking-wider text-slate-500 border-b border-surface-3">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.drivers.map((d) => (
                      <tr key={d.id} className="border-b border-surface-3/50 hover:bg-surface-2/50 transition-colors">
                        <td className="px-4 py-3">
                          <span className="font-medium text-slate-200">{d.first_name} {d.last_name}</span>
                          {!d.nin_verified && (
                            <span className="ml-1.5 text-[10px] px-1.5 py-0.5 rounded bg-yellow-500/10 text-yellow-500 border border-yellow-500/20">Unverified</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-slate-400 font-mono">{d.phone}</td>
                        <td className="px-4 py-3"><StatusBadge status={d.status} /></td>
                        <td className="px-4 py-3">
                          <span style={{ color: d.average_rating >= 4.5 ? '#22c55e' : d.average_rating >= 4.0 ? '#eab308' : '#ef4444' }}>
                            ★ {d.average_rating.toFixed(1)}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-slate-400 font-mono">{d.total_trips.toLocaleString()}</td>
                        <td className="px-4 py-3">
                          <span className="px-2 py-0.5 rounded text-xs font-mono" style={{
                            background: d.credit_score > 120 ? 'rgba(34,197,94,0.1)' : d.credit_score > 70 ? 'rgba(234,179,8,0.1)' : 'rgba(239,68,68,0.1)',
                            color: d.credit_score > 120 ? '#22c55e' : d.credit_score > 70 ? '#eab308' : '#ef4444',
                          }}>
                            {d.credit_score}/200
                          </span>
                        </td>
                        <td className="px-4 py-3 text-slate-500">{d.contract_type || '—'}</td>
                        <td className="px-4 py-3 text-slate-500 font-mono">{d.drivers_license_expiry || '—'}</td>
                        <td className="px-4 py-3">
                          <div className="flex gap-1">
                            <Button variant="ghost" size="sm" onClick={() => setEditDriver(d)}>Edit</Button>
                            {d.status === 'pending' && (
                              <Button variant="ghost" size="sm" onClick={() => handleActivate(d.id)}
                                className="!text-green-400">Activate</Button>
                            )}
                            {d.status === 'active' && (
                              <Button variant="ghost" size="sm" onClick={() => handleSuspend(d.id)}
                                className="!text-red-400">Suspend</Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Pagination */}
            <div className="flex items-center justify-between mt-4">
              <span className="text-xs text-slate-500">
                Showing {page * pageSize + 1}–{Math.min((page + 1) * pageSize, data.total)} of {data.total}
              </span>
              <div className="flex gap-2">
                <Button variant="secondary" size="sm" onClick={() => setPage(Math.max(0, page - 1))} disabled={page === 0}>Previous</Button>
                <Button variant="secondary" size="sm" onClick={() => setPage(page + 1)} disabled={(page + 1) * pageSize >= data.total}>Next</Button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Create Modal */}
      <CreateDriverModal open={showCreate} onClose={() => setShowCreate(false)} onCreated={() => { setShowCreate(false); refetch(); }} />

      {/* Edit Modal */}
      {editDriver && (
        <EditDriverModal driver={editDriver} onClose={() => setEditDriver(null)} onUpdated={() => { setEditDriver(null); refetch(); }} />
      )}
    </div>
  );
}

// ─── Create Driver Modal ───

function CreateDriverModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    first_name: '', last_name: '', phone: '', email: '',
    nin: '', drivers_license_number: '', contract_type: 'full_time',
    monthly_rental_amount: '', emergency_contact_name: '', emergency_contact_phone: '',
  });
  const [saving, setSaving] = useState(false);

  const set = (field: string, value: string) => setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async () => {
    setSaving(true);
    try {
      await api.create({
        ...form,
        monthly_rental_amount: form.monthly_rental_amount ? Number(form.monthly_rental_amount) : undefined,
      } as any);
      toast.success('Driver onboarded');
      onCreated();
    } catch (err: any) {
      toast.error(err.body || 'Failed to onboard driver');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title="Onboard New Driver" width="max-w-xl">
      <div className="grid grid-cols-2 gap-4">
        <Input label="First Name" value={form.first_name} onChange={(e) => set('first_name', e.target.value)} placeholder="Chukwuemeka" />
        <Input label="Last Name" value={form.last_name} onChange={(e) => set('last_name', e.target.value)} placeholder="Okonkwo" />
        <Input label="Phone" value={form.phone} onChange={(e) => set('phone', e.target.value)} placeholder="+2348012345678" />
        <Input label="Email" value={form.email} onChange={(e) => set('email', e.target.value)} placeholder="driver@email.com" />
        <Input label="NIN" value={form.nin} onChange={(e) => set('nin', e.target.value)} placeholder="12345678901" />
        <Input label="License No." value={form.drivers_license_number} onChange={(e) => set('drivers_license_number', e.target.value)} placeholder="DL-123456" />
        <Select label="Contract Type" value={form.contract_type} onChange={(e) => set('contract_type', e.target.value)}
          options={[
            { value: 'full_time', label: 'Full Time' },
            { value: 'part_time', label: 'Part Time' },
            { value: 'lease', label: 'Lease' },
          ]}
        />
        <Input label="Monthly Rental (₦)" type="number" value={form.monthly_rental_amount} onChange={(e) => set('monthly_rental_amount', e.target.value)} placeholder="200000" />
        <Input label="Emergency Contact" value={form.emergency_contact_name} onChange={(e) => set('emergency_contact_name', e.target.value)} />
        <Input label="Emergency Phone" value={form.emergency_contact_phone} onChange={(e) => set('emergency_contact_phone', e.target.value)} />
      </div>
      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button onClick={handleSubmit} disabled={saving || !form.first_name || !form.last_name || !form.phone}>
          {saving ? 'Creating...' : 'Onboard Driver'}
        </Button>
      </div>
    </Modal>
  );
}

// ─── Edit Driver Modal ───

function EditDriverModal({ driver, onClose, onUpdated }: { driver: Driver; onClose: () => void; onUpdated: () => void }) {
  const [form, setForm] = useState({
    phone: driver.phone,
    email: driver.email || '',
    address: driver.address || '',
    notes: '',
  });
  const [saving, setSaving] = useState(false);

  const set = (field: string, value: string) => setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async () => {
    setSaving(true);
    try {
      await api.update(driver.id, form as any);
      toast.success('Driver updated');
      onUpdated();
    } catch (err: any) {
      toast.error(err.body || 'Failed to update');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={`Edit ${driver.first_name} ${driver.last_name}`}>
      <div className="space-y-4">
        <div className="text-xs text-slate-500 bg-surface-1 rounded-lg p-3 flex justify-between">
          <span>Status: <StatusBadge status={driver.status} /></span>
          <span>Credit: {driver.credit_score}/200</span>
        </div>
        <Input label="Phone" value={form.phone} onChange={(e) => set('phone', e.target.value)} />
        <Input label="Email" value={form.email} onChange={(e) => set('email', e.target.value)} />
        <Input label="Address" value={form.address} onChange={(e) => set('address', e.target.value)} />
      </div>
      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button onClick={handleSubmit} disabled={saving}>{saving ? 'Saving...' : 'Save Changes'}</Button>
      </div>
    </Modal>
  );
}
