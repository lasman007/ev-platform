'use client';

import { useState, useCallback } from 'react';
import {
  assignments as api, vehicles as vehiclesApi, drivers as driversApi,
  Assignment, Vehicle, Driver,
} from '@/lib/api';
import { useApiData } from '@/hooks/use-api-data';
import { PageHeader } from '@/components/layout/app-shell';
import {
  StatusBadge, Button, Input, Select, Modal,
  TableSkeleton, EmptyState, ErrorState,
} from '@/components/ui/shared';
import toast from 'react-hot-toast';

export default function AssignmentsPage() {
  const [activeOnly, setActiveOnly] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [endingAssignment, setEndingAssignment] = useState<Assignment | null>(null);

  const { data, loading, error, refetch } = useApiData(
    useCallback(
      () => api.list({ active_only: activeOnly, limit: 100 }),
      [activeOnly]
    )
  );

  return (
    <div>
      <PageHeader
        title="Vehicle Assignments"
        subtitle={data ? `${data.total} assignments ${activeOnly ? '(active)' : '(all)'}` : undefined}
        actions={<Button onClick={() => setShowCreate(true)}>+ New Assignment</Button>}
      />

      {/* Filters */}
      <div className="px-6 py-3 flex items-center gap-3 border-b border-surface-3">
        <button
          onClick={() => setActiveOnly(true)}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
            activeOnly ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30' : 'text-slate-500 hover:text-slate-300 border border-transparent'
          }`}
        >
          Active Only
        </button>
        <button
          onClick={() => setActiveOnly(false)}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
            !activeOnly ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30' : 'text-slate-500 hover:text-slate-300 border border-transparent'
          }`}
        >
          All History
        </button>
      </div>

      {/* Table */}
      <div className="p-6">
        {error ? (
          <ErrorState message={error} onRetry={refetch} />
        ) : loading ? (
          <TableSkeleton rows={6} cols={7} />
        ) : !data?.assignments.length ? (
          <EmptyState message={activeOnly ? 'No active assignments' : 'No assignments found'} icon="🔗" />
        ) : (
          <div className="rounded-xl border border-surface-3 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="bg-surface-2">
                    {['Vehicle', 'Driver', 'Start Date', 'Expected End', 'Status', 'End Reason', 'Actions'].map((h) => (
                      <th key={h} className="px-4 py-3 text-left font-medium text-[11px] uppercase tracking-wider text-slate-500 border-b border-surface-3">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.assignments.map((a) => (
                    <tr key={a.id} className="border-b border-surface-3/50 hover:bg-surface-2/50 transition-colors">
                      <td className="px-4 py-3">
                        <div className="font-mono font-medium text-slate-200">{a.vehicle_plate || `Vehicle #${a.vehicle_id}`}</div>
                        <div className="text-[11px] text-slate-500">{a.vehicle_make_model}</div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-200">{a.driver_name || `Driver #${a.driver_id}`}</div>
                        <div className="text-[11px] text-slate-500 font-mono">{a.driver_phone}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-400 font-mono">{a.start_date}</td>
                      <td className="px-4 py-3 text-slate-400 font-mono">{a.expected_end_date || '—'}</td>
                      <td className="px-4 py-3">
                        {a.is_active ? (
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-green-500/10 text-green-400 border border-green-500/20">
                            <span className="w-1.5 h-1.5 rounded-full bg-green-400" />
                            Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-gray-500/10 text-slate-400 border border-slate-500/20">
                            Ended {a.actual_end_date}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-slate-500">
                        {a.end_reason ? a.end_reason.replace('_', ' ') : '—'}
                      </td>
                      <td className="px-4 py-3">
                        {a.is_active && (
                          <Button variant="danger" size="sm" onClick={() => setEndingAssignment(a)}>
                            End Assignment
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Create Assignment Modal */}
      <CreateAssignmentModal
        open={showCreate}
        onClose={() => setShowCreate(false)}
        onCreated={() => { setShowCreate(false); refetch(); }}
      />

      {/* End Assignment Modal */}
      {endingAssignment && (
        <EndAssignmentModal
          assignment={endingAssignment}
          onClose={() => setEndingAssignment(null)}
          onEnded={() => { setEndingAssignment(null); refetch(); }}
        />
      )}
    </div>
  );
}


// ─── Create Assignment Modal ───

function CreateAssignmentModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    vehicle_id: '',
    driver_id: '',
    start_date: new Date().toISOString().split('T')[0],
    expected_end_date: '',
    assignment_notes: '',
  });
  const [saving, setSaving] = useState(false);

  // Fetch available vehicles and active drivers
  const { data: vehicleData } = useApiData(
    useCallback(() => vehiclesApi.list({ status: 'available', limit: 200 }), [])
  );
  const { data: driverData } = useApiData(
    useCallback(() => driversApi.list({ status: 'active', limit: 200 }), [])
  );

  const set = (field: string, value: string) => setForm((f) => ({ ...f, [field]: value }));

  const handleSubmit = async () => {
    setSaving(true);
    try {
      await api.create({
        vehicle_id: Number(form.vehicle_id),
        driver_id: Number(form.driver_id),
        start_date: form.start_date,
        expected_end_date: form.expected_end_date || undefined,
        assignment_notes: form.assignment_notes || undefined,
      });
      toast.success('Vehicle assigned to driver');
      onCreated();
    } catch (err: any) {
      const msg = (() => {
        try { return JSON.parse(err.body)?.detail; } catch { return err.body || 'Failed to create assignment'; }
      })();
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  };

  const availableVehicles = vehicleData?.vehicles || [];
  const activeDrivers = driverData?.drivers || [];

  return (
    <Modal open={open} onClose={onClose} title="Assign Vehicle to Driver" width="max-w-lg">
      <div className="space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">Vehicle (available only)</label>
          <select
            value={form.vehicle_id}
            onChange={(e) => set('vehicle_id', e.target.value)}
            className="w-full rounded-lg border border-surface-3 bg-surface-1 px-3 py-2.5 text-sm text-slate-200 outline-none"
          >
            <option value="">Select a vehicle...</option>
            {availableVehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.plate_number} — {v.make} {v.model} ({v.year})
              </option>
            ))}
          </select>
          {availableVehicles.length === 0 && (
            <p className="text-[11px] text-yellow-400 mt-1">No available vehicles found</p>
          )}
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">Driver (active only)</label>
          <select
            value={form.driver_id}
            onChange={(e) => set('driver_id', e.target.value)}
            className="w-full rounded-lg border border-surface-3 bg-surface-1 px-3 py-2.5 text-sm text-slate-200 outline-none"
          >
            <option value="">Select a driver...</option>
            {activeDrivers.map((d) => (
              <option key={d.id} value={d.id}>
                {d.first_name} {d.last_name} — {d.phone}
              </option>
            ))}
          </select>
          {activeDrivers.length === 0 && (
            <p className="text-[11px] text-yellow-400 mt-1">No active drivers available</p>
          )}
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Input label="Start Date" type="date" value={form.start_date} onChange={(e) => set('start_date', e.target.value)} />
          <Input label="Expected End Date" type="date" value={form.expected_end_date} onChange={(e) => set('expected_end_date', e.target.value)} />
        </div>

        <div className="space-y-1.5">
          <label className="block text-xs font-medium text-slate-400">Notes</label>
          <textarea
            value={form.assignment_notes}
            onChange={(e) => set('assignment_notes', e.target.value)}
            rows={2}
            placeholder="Optional notes about this assignment..."
            className="w-full rounded-lg border border-surface-3 bg-surface-1 px-3 py-2.5 text-sm text-slate-200 outline-none resize-none placeholder:text-slate-600 focus:border-blue-500/50"
          />
        </div>
      </div>

      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button onClick={handleSubmit} disabled={saving || !form.vehicle_id || !form.driver_id}>
          {saving ? 'Assigning...' : 'Assign Vehicle'}
        </Button>
      </div>
    </Modal>
  );
}


// ─── End Assignment Modal ───

function EndAssignmentModal({ assignment, onClose, onEnded }: { assignment: Assignment; onClose: () => void; onEnded: () => void }) {
  const [form, setForm] = useState({ end_reason: 'contract_ended', end_notes: '' });
  const [saving, setSaving] = useState(false);

  const handleSubmit = async () => {
    setSaving(true);
    try {
      await api.end(assignment.id, {
        end_reason: form.end_reason,
        end_notes: form.end_notes || undefined,
      });
      toast.success('Assignment ended');
      onEnded();
    } catch (err: any) {
      toast.error(err.body || 'Failed to end assignment');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open onClose={onClose} title="End Assignment">
      <div className="space-y-4">
        <div className="bg-surface-1 rounded-lg p-3 text-xs space-y-1">
          <div className="flex justify-between">
            <span className="text-slate-500">Vehicle</span>
            <span className="text-slate-200 font-mono">{assignment.vehicle_plate}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-500">Driver</span>
            <span className="text-slate-200">{assignment.driver_name}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-500">Active since</span>
            <span className="text-slate-200 font-mono">{assignment.start_date}</span>
          </div>
        </div>

        <Select
          label="Reason for ending"
          value={form.end_reason}
          onChange={(e) => setForm((f) => ({ ...f, end_reason: e.target.value }))}
          options={[
            { value: 'contract_ended', label: 'Contract Ended / Expired' },
            { value: 'driver_suspended', label: 'Driver Suspended' },
            { value: 'driver_requested', label: 'Driver Requested' },
            { value: 'admin_reassignment', label: 'Administrative Reassignment' },
          ]}
        />

        {form.end_reason === 'driver_suspended' && (
          <div className="text-[11px] text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
            This will also suspend the driver, preventing future assignments until reactivated.
          </div>
        )}

        <div className="space-y-1.5">
          <label className="block text-xs font-medium text-slate-400">Notes</label>
          <textarea
            value={form.end_notes}
            onChange={(e) => setForm((f) => ({ ...f, end_notes: e.target.value }))}
            rows={2}
            placeholder="Reason details..."
            className="w-full rounded-lg border border-surface-3 bg-surface-1 px-3 py-2.5 text-sm text-slate-200 outline-none resize-none placeholder:text-slate-600 focus:border-blue-500/50"
          />
        </div>
      </div>

      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button variant="danger" onClick={handleSubmit} disabled={saving}>
          {saving ? 'Ending...' : 'End Assignment'}
        </Button>
      </div>
    </Modal>
  );
}
