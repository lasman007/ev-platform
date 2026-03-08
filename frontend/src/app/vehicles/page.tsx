'use client';

import { useState, useCallback } from 'react';
import { vehicles as api, Vehicle } from '@/lib/api';
import { useApiData } from '@/hooks/use-api-data';
import { PageHeader } from '@/components/layout/app-shell';
import {
  StatusBadge, SocBar, Button, Input, Select, Modal,
  TableSkeleton, EmptyState, ErrorState,
} from '@/components/ui/shared';
import toast from 'react-hot-toast';

const STATUS_OPTIONS = [
  { value: '', label: 'All Statuses' },
  { value: 'available', label: 'Available' },
  { value: 'assigned', label: 'Assigned' },
  { value: 'in_service', label: 'In Service' },
  { value: 'charging', label: 'Charging' },
  { value: 'maintenance', label: 'Maintenance' },
  { value: 'out_of_service', label: 'Out of Service' },
];

export default function VehiclesPage() {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(0);
  const [showCreate, setShowCreate] = useState(false);
  const [editVehicle, setEditVehicle] = useState<Vehicle | null>(null);
  const pageSize = 20;

  const { data, loading, error, refetch } = useApiData(
    useCallback(
      () => api.list({ skip: page * pageSize, limit: pageSize, status: statusFilter || undefined, search: search || undefined }),
      [page, statusFilter, search]
    )
  );

  return (
    <div>
      <PageHeader
        title="Vehicles"
        subtitle={data ? `${data.total} vehicles registered` : undefined}
        actions={<Button onClick={() => setShowCreate(true)}>+ Add Vehicle</Button>}
      />

      {/* Filters */}
      <div className="px-6 py-3 flex items-center gap-3 border-b border-surface-3">
        <input
          type="text"
          placeholder="Search plate, make, model..."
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
        ) : !data?.vehicles.length ? (
          <EmptyState message="No vehicles found" icon="🚗" />
        ) : (
          <>
            <div className="rounded-xl border border-surface-3 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="bg-surface-2">
                      {['Plate', 'Make/Model', 'Year', 'Status', 'SoC', 'Mileage', 'Charger', 'Insurance Exp', ''].map((h) => (
                        <th key={h} className="px-4 py-3 text-left font-medium text-[11px] uppercase tracking-wider text-slate-500 border-b border-surface-3">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.vehicles.map((v) => (
                      <tr key={v.id} className="border-b border-surface-3/50 hover:bg-surface-2/50 transition-colors">
                        <td className="px-4 py-3">
                          <span className="font-mono font-medium text-slate-200">{v.plate_number}</span>
                        </td>
                        <td className="px-4 py-3 text-slate-400">{v.make} {v.model}</td>
                        <td className="px-4 py-3 text-slate-400">{v.year}</td>
                        <td className="px-4 py-3"><StatusBadge status={v.status} /></td>
                        <td className="px-4 py-3"><SocBar value={v.current_soc} /></td>
                        <td className="px-4 py-3 text-slate-400 font-mono">{v.current_mileage_km.toLocaleString()} km</td>
                        <td className="px-4 py-3 text-slate-500">{v.charger_type || '—'}</td>
                        <td className="px-4 py-3 text-slate-500">{v.insurance_expiry || '—'}</td>
                        <td className="px-4 py-3">
                          <Button variant="ghost" size="sm" onClick={() => setEditVehicle(v)}>Edit</Button>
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
                <Button variant="secondary" size="sm" onClick={() => setPage(Math.max(0, page - 1))} disabled={page === 0}>
                  Previous
                </Button>
                <Button variant="secondary" size="sm" onClick={() => setPage(page + 1)} disabled={(page + 1) * pageSize >= data.total}>
                  Next
                </Button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Create Modal */}
      <CreateVehicleModal open={showCreate} onClose={() => setShowCreate(false)} onCreated={() => { setShowCreate(false); refetch(); }} />

      {/* Edit Modal */}
      {editVehicle && (
        <EditVehicleModal vehicle={editVehicle} onClose={() => setEditVehicle(null)} onUpdated={() => { setEditVehicle(null); refetch(); }} />
      )}
    </div>
  );
}

// ─── Create Vehicle Modal ───

function CreateVehicleModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    plate_number: '', vin: '', make: '', model: '', year: new Date().getFullYear(),
    color: '', battery_capacity_kwh: '', range_km: '', charger_type: 'CCS',
  });
  const [saving, setSaving] = useState(false);

  const set = (field: string, value: string | number) => setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async () => {
    setSaving(true);
    try {
      await api.create({
        ...form,
        year: Number(form.year),
        battery_capacity_kwh: form.battery_capacity_kwh ? Number(form.battery_capacity_kwh) : undefined,
        range_km: form.range_km ? Number(form.range_km) : undefined,
      } as any);
      toast.success('Vehicle created');
      onCreated();
    } catch (err: any) {
      toast.error(err.body || 'Failed to create vehicle');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title="Register New Vehicle" width="max-w-xl">
      <div className="grid grid-cols-2 gap-4">
        <Input label="Plate Number" value={form.plate_number} onChange={(e) => set('plate_number', e.target.value)} placeholder="LAG-123AB" />
        <Input label="VIN" value={form.vin} onChange={(e) => set('vin', e.target.value)} placeholder="Vehicle ID Number" />
        <Input label="Make" value={form.make} onChange={(e) => set('make', e.target.value)} placeholder="BYD" />
        <Input label="Model" value={form.model} onChange={(e) => set('model', e.target.value)} placeholder="e6" />
        <Input label="Year" type="number" value={form.year} onChange={(e) => set('year', e.target.value)} />
        <Input label="Color" value={form.color} onChange={(e) => set('color', e.target.value)} placeholder="White" />
        <Input label="Battery (kWh)" type="number" value={form.battery_capacity_kwh} onChange={(e) => set('battery_capacity_kwh', e.target.value)} placeholder="82" />
        <Input label="Range (km)" type="number" value={form.range_km} onChange={(e) => set('range_km', e.target.value)} placeholder="400" />
        <Select label="Charger Type" value={form.charger_type} onChange={(e) => set('charger_type', e.target.value)}
          options={[{ value: 'CCS', label: 'CCS' }, { value: 'Type 2', label: 'Type 2' }, { value: 'CHAdeMO', label: 'CHAdeMO' }]} />
      </div>
      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button onClick={handleSubmit} disabled={saving || !form.plate_number || !form.vin || !form.make || !form.model}>
          {saving ? 'Creating...' : 'Register Vehicle'}
        </Button>
      </div>
    </Modal>
  );
}

// ─── Edit Vehicle Modal ───

function EditVehicleModal({ vehicle, onClose, onUpdated }: { vehicle: Vehicle; onClose: () => void; onUpdated: () => void }) {
  const [form, setForm] = useState({
    status: vehicle.status,
    color: vehicle.color || '',
    notes: vehicle.notes || '',
  });
  const [saving, setSaving] = useState(false);

  const set = (field: string, value: string) => setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async () => {
    setSaving(true);
    try {
      await api.update(vehicle.id, form as any);
      toast.success('Vehicle updated');
      onUpdated();
    } catch (err: any) {
      toast.error(err.body || 'Failed to update');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={`Edit ${vehicle.plate_number}`}>
      <div className="space-y-4">
        <div className="text-xs text-slate-500 bg-surface-1 rounded-lg p-3">
          {vehicle.make} {vehicle.model} ({vehicle.year}) · VIN: <span className="font-mono">{vehicle.vin}</span>
        </div>
        <Select label="Status" value={form.status} onChange={(e) => set('status', e.target.value)}
          options={[
            { value: 'available', label: 'Available' },
            { value: 'charging', label: 'Charging' },
            { value: 'maintenance', label: 'Maintenance' },
            { value: 'out_of_service', label: 'Out of Service' },
          ]}
        />
        {vehicle.status === 'assigned' && (
          <div className="text-[11px] text-violet-400 bg-violet-500/10 border border-violet-500/20 rounded-lg px-3 py-2">
            This vehicle is currently assigned to a driver. To change status, end the assignment first.
          </div>
        )}
        <Input label="Color" value={form.color} onChange={(e) => set('color', e.target.value)} />
        <div className="space-y-1.5">
          <label className="block text-xs font-medium text-slate-400">Notes</label>
          <textarea
            value={form.notes}
            onChange={(e) => set('notes', e.target.value)}
            rows={3}
            className="w-full rounded-lg border border-surface-3 bg-surface-1 px-3 py-2.5 text-sm text-slate-200 outline-none resize-none focus:border-blue-500/50"
          />
        </div>
      </div>
      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button onClick={handleSubmit} disabled={saving}>{saving ? 'Saving...' : 'Save Changes'}</Button>
      </div>
    </Modal>
  );
}
