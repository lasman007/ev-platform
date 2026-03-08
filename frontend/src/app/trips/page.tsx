'use client';

import { useState, useCallback } from 'react';
import {
  trips as api, Trip, TripStats, EligibleDriver, FareEstimate,
} from '@/lib/api';
import { useApiData, usePolling } from '@/hooks/use-api-data';
import { PageHeader } from '@/components/layout/app-shell';
import {
  StatusBadge, KPICard, Button, Input, Select, Modal,
  TableSkeleton, EmptyState, ErrorState,
} from '@/components/ui/shared';
import toast from 'react-hot-toast';

const STATUS_CONFIG: Record<string, { color: string; label: string }> = {
  requested: { color: '#eab308', label: 'Requested' },
  dispatched: { color: '#3b82f6', label: 'Dispatched' },
  driver_en_route: { color: '#8b5cf6', label: 'En Route' },
  in_progress: { color: '#22c55e', label: 'In Progress' },
  completed: { color: '#16a34a', label: 'Completed' },
  cancelled: { color: '#ef4444', label: 'Cancelled' },
};

function TripStatusBadge({ status }: { status: string }) {
  const cfg = STATUS_CONFIG[status] || { color: '#6b7280', label: status };
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium"
      style={{ background: `${cfg.color}15`, color: cfg.color, border: `1px solid ${cfg.color}22` }}>
      <span className="w-1.5 h-1.5 rounded-full" style={{ background: cfg.color }} />
      {cfg.label}
    </span>
  );
}

function formatNaira(amount: number | null) {
  if (amount === null || amount === undefined) return '—';
  return `₦${amount.toLocaleString('en-NG', { minimumFractionDigits: 0 })}`;
}

function timeAgo(dateStr: string | null) {
  if (!dateStr) return '—';
  const diff = Date.now() - new Date(dateStr).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

export default function TripsPage() {
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(0);
  const [showCreate, setShowCreate] = useState(false);
  const [dispatchTrip, setDispatchTrip] = useState<Trip | null>(null);
  const [actionTrip, setActionTrip] = useState<Trip | null>(null);
  const pageSize = 20;

  const { data, loading, error, refetch } = useApiData(
    useCallback(
      () => api.list({ status: statusFilter || undefined, skip: page * pageSize, limit: pageSize }),
      [statusFilter, page]
    )
  );

  const stats = useApiData<TripStats>(useCallback(() => api.stats(), []));

  // Auto-refresh active trips
  usePolling(refetch, 15000);

  const st = stats.data;

  return (
    <div>
      <PageHeader
        title="Trip Management"
        subtitle={data ? `${data.total} trips total` : undefined}
        actions={<Button onClick={() => setShowCreate(true)}>+ New Trip</Button>}
      />

      {/* KPI Row */}
      {st && (
        <div className="px-6 pt-4 grid grid-cols-2 lg:grid-cols-6 gap-3">
          <KPICard title="Requested" value={st.requested} accentColor="#eab308" />
          <KPICard title="Dispatched" value={st.dispatched} accentColor="#3b82f6" />
          <KPICard title="In Progress" value={st.in_progress} accentColor="#22c55e" />
          <KPICard title="Completed Today" value={st.completed_today} accentColor="#16a34a" />
          <KPICard title="Cancelled Today" value={st.cancelled_today} accentColor="#ef4444" />
          <KPICard title="Revenue Today" value={formatNaira(st.revenue_today)} accentColor="#22d3ee" />
        </div>
      )}

      {/* Filters */}
      <div className="px-6 py-3 flex items-center gap-2 border-b border-surface-3 mt-2">
        {['', 'requested', 'dispatched', 'in_progress', 'completed', 'cancelled'].map((s) => (
          <button
            key={s}
            onClick={() => { setStatusFilter(s); setPage(0); }}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
              statusFilter === s ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30' : 'text-slate-500 hover:text-slate-300 border border-transparent'
            }`}
          >
            {s ? (STATUS_CONFIG[s]?.label || s) : 'All'}
          </button>
        ))}
      </div>

      {/* Table */}
      <div className="p-6">
        {error ? (
          <ErrorState message={error} onRetry={refetch} />
        ) : loading ? (
          <TableSkeleton rows={8} cols={8} />
        ) : !data?.trips.length ? (
          <EmptyState message="No trips found" icon="🛣" />
        ) : (
          <>
            <div className="rounded-xl border border-surface-3 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="bg-surface-2">
                      {['ID', 'Status', 'Rider', 'Pickup → Dest', 'Driver', 'Fare', 'Payment', 'Time', 'Actions'].map((h) => (
                        <th key={h} className="px-4 py-3 text-left font-medium text-[11px] uppercase tracking-wider text-slate-500 border-b border-surface-3">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.trips.map((t) => (
                      <tr key={t.id} className="border-b border-surface-3/50 hover:bg-surface-2/50 transition-colors">
                        <td className="px-4 py-3 font-mono text-slate-400">#{t.id}</td>
                        <td className="px-4 py-3"><TripStatusBadge status={t.status} /></td>
                        <td className="px-4 py-3">
                          <div className="text-slate-200">{t.rider_name || '—'}</div>
                          <div className="text-[11px] text-slate-500 font-mono">{t.rider_phone}</div>
                        </td>
                        <td className="px-4 py-3">
                          <div className="text-slate-300 text-[11px]">{t.pickup_address || `${t.pickup_lat.toFixed(3)}, ${t.pickup_lng.toFixed(3)}`}</div>
                          <div className="text-slate-500">→ {t.destination_address || `${t.destination_lat.toFixed(3)}, ${t.destination_lng.toFixed(3)}`}</div>
                        </td>
                        <td className="px-4 py-3">
                          {t.driver_name ? (
                            <div>
                              <div className="text-slate-200">{t.driver_name}</div>
                              <div className="text-[11px] text-slate-500 font-mono">{t.vehicle_plate}</div>
                            </div>
                          ) : (
                            <span className="text-slate-600">Unassigned</span>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-mono text-slate-200">
                            {t.status === 'completed' ? formatNaira(t.actual_fare) : formatNaira(t.estimated_fare)}
                          </div>
                          {t.estimated_distance_km && (
                            <div className="text-[11px] text-slate-500">{t.estimated_distance_km} km</div>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <span className="text-slate-400 capitalize">{t.payment_method || '—'}</span>
                        </td>
                        <td className="px-4 py-3 text-slate-500">{timeAgo(t.requested_at)}</td>
                        <td className="px-4 py-3">
                          <div className="flex gap-1">
                            {t.status === 'requested' && (
                              <Button variant="primary" size="sm" onClick={() => setDispatchTrip(t)}>Dispatch</Button>
                            )}
                            {['dispatched', 'driver_en_route', 'in_progress'].includes(t.status) && (
                              <Button variant="ghost" size="sm" onClick={() => setActionTrip(t)}>Actions</Button>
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

      {/* Create Trip Modal */}
      <CreateTripModal open={showCreate} onClose={() => setShowCreate(false)} onCreated={() => { setShowCreate(false); refetch(); stats.refetch(); }} />

      {/* Dispatch Modal */}
      {dispatchTrip && (
        <DispatchModal trip={dispatchTrip} onClose={() => setDispatchTrip(null)} onDispatched={() => { setDispatchTrip(null); refetch(); stats.refetch(); }} />
      )}

      {/* Trip Actions Modal */}
      {actionTrip && (
        <TripActionsModal trip={actionTrip} onClose={() => setActionTrip(null)} onUpdated={() => { setActionTrip(null); refetch(); stats.refetch(); }} />
      )}
    </div>
  );
}


// ─── Create Trip Modal ───

function CreateTripModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    rider_name: '', rider_phone: '',
    pickup_lat: '9.0700', pickup_lng: '7.4800', pickup_address: '',
    destination_lat: '9.0400', destination_lng: '7.5200', destination_address: '',
    payment_method: 'cash', notes: '',
  });
  const [fareEstimate, setFareEstimate] = useState<FareEstimate | null>(null);
  const [saving, setSaving] = useState(false);

  const set = (field: string, value: string) => setForm((f) => ({ ...f, [field]: value }));

  const estimateFare = async () => {
    try {
      const est = await api.estimateFare(
        Number(form.pickup_lat), Number(form.pickup_lng),
        Number(form.destination_lat), Number(form.destination_lng)
      );
      setFareEstimate(est);
    } catch { setFareEstimate(null); }
  };

  const handleSubmit = async () => {
    setSaving(true);
    try {
      await api.create({
        rider_name: form.rider_name || undefined,
        rider_phone: form.rider_phone || undefined,
        pickup_lat: Number(form.pickup_lat),
        pickup_lng: Number(form.pickup_lng),
        pickup_address: form.pickup_address || undefined,
        destination_lat: Number(form.destination_lat),
        destination_lng: Number(form.destination_lng),
        destination_address: form.destination_address || undefined,
        payment_method: form.payment_method || undefined,
        notes: form.notes || undefined,
      });
      toast.success('Trip created');
      onCreated();
    } catch (err: any) {
      const msg = (() => { try { return JSON.parse(err.body)?.detail; } catch { return err.body || 'Failed'; } })();
      toast.error(msg);
    } finally { setSaving(false); }
  };

  return (
    <Modal open={open} onClose={onClose} title="Create New Trip" width="max-w-xl">
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <Input label="Rider Name" value={form.rider_name} onChange={(e) => set('rider_name', e.target.value)} placeholder="Chioma Okwu" />
          <Input label="Rider Phone" value={form.rider_phone} onChange={(e) => set('rider_phone', e.target.value)} placeholder="+2348012345678" />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Input label="Pickup Address" value={form.pickup_address} onChange={(e) => set('pickup_address', e.target.value)} placeholder="Lekki Phase 1" />
          <Input label="Destination Address" value={form.destination_address} onChange={(e) => set('destination_address', e.target.value)} placeholder="Victoria Island" />
        </div>

        <div className="grid grid-cols-4 gap-3">
          <Input label="Pickup Lat" type="number" step="0.0001" value={form.pickup_lat} onChange={(e) => set('pickup_lat', e.target.value)} />
          <Input label="Pickup Lng" type="number" step="0.0001" value={form.pickup_lng} onChange={(e) => set('pickup_lng', e.target.value)} />
          <Input label="Dest Lat" type="number" step="0.0001" value={form.destination_lat} onChange={(e) => set('destination_lat', e.target.value)} />
          <Input label="Dest Lng" type="number" step="0.0001" value={form.destination_lng} onChange={(e) => set('destination_lng', e.target.value)} />
        </div>

        <div className="flex items-end gap-3">
          <div className="flex-1">
            <Select label="Payment Method" value={form.payment_method} onChange={(e) => set('payment_method', e.target.value)}
              options={[{ value: 'cash', label: 'Cash' }, { value: 'transfer', label: 'Transfer' }, { value: 'pos', label: 'POS' }]} />
          </div>
          <Button variant="secondary" onClick={estimateFare}>Estimate Fare</Button>
        </div>

        {fareEstimate && (
          <div className="bg-surface-1 border border-surface-3 rounded-lg p-3 text-xs space-y-1">
            <div className="flex justify-between"><span className="text-slate-500">Distance</span><span className="font-mono">{fareEstimate.estimated_distance_km} km</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Base Fare</span><span className="font-mono">{formatNaira(fareEstimate.base_fare)}</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Per km × {fareEstimate.estimated_distance_km}</span><span className="font-mono">{formatNaira(fareEstimate.per_km_rate * fareEstimate.estimated_distance_km)}</span></div>
            <div className="flex justify-between font-bold border-t border-surface-3 pt-1 mt-1">
              <span className="text-green-400">Estimated Fare</span>
              <span className="text-green-400 font-mono">{formatNaira(fareEstimate.estimated_fare)}</span>
            </div>
          </div>
        )}

        <Input label="Notes" value={form.notes} onChange={(e) => set('notes', e.target.value)} placeholder="Special instructions..." />
      </div>

      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button onClick={handleSubmit} disabled={saving || !form.pickup_lat || !form.destination_lat}>
          {saving ? 'Creating...' : 'Create Trip'}
        </Button>
      </div>
    </Modal>
  );
}


// ─── Dispatch Modal (assign driver) ───

function DispatchModal({ trip, onClose, onDispatched }: { trip: Trip; onClose: () => void; onDispatched: () => void }) {
  const [selectedDriver, setSelectedDriver] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);

  const { data: eligible, loading } = useApiData<EligibleDriver[]>(
    useCallback(() => api.eligibleDrivers(trip.pickup_lat, trip.pickup_lng), [trip.pickup_lat, trip.pickup_lng])
  );

  const handleDispatch = async () => {
    if (!selectedDriver) return;
    setSaving(true);
    try {
      await api.dispatch(trip.id, selectedDriver);
      toast.success('Trip dispatched');
      onDispatched();
    } catch (err: any) {
      const msg = (() => { try { return JSON.parse(err.body)?.detail; } catch { return err.body || 'Failed'; } })();
      toast.error(msg);
    } finally { setSaving(false); }
  };

  return (
    <Modal open onClose={onClose} title={`Dispatch Trip #${trip.id}`} width="max-w-lg">
      <div className="space-y-4">
        <div className="bg-surface-1 rounded-lg p-3 text-xs space-y-1">
          <div className="flex justify-between"><span className="text-slate-500">Rider</span><span>{trip.rider_name || '—'} ({trip.rider_phone})</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Route</span><span>{trip.pickup_address || 'Pickup'} → {trip.destination_address || 'Destination'}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Est. Fare</span><span className="text-green-400 font-mono">{formatNaira(trip.estimated_fare)}</span></div>
        </div>

        <div>
          <p className="text-xs font-medium text-slate-400 mb-2">
            Eligible Drivers {eligible ? `(${eligible.length})` : ''} — sorted by distance to pickup
          </p>
          {loading ? (
            <div className="text-xs text-slate-500 animate-pulse py-4 text-center">Finding eligible drivers...</div>
          ) : !eligible?.length ? (
            <div className="text-xs text-yellow-400 py-4 text-center">No eligible drivers available. Ensure drivers are assigned to vehicles with SoC &gt; 20%.</div>
          ) : (
            <div className="space-y-1.5 max-h-64 overflow-y-auto">
              {eligible.map((d) => (
                <button
                  key={d.driver_id}
                  onClick={() => setSelectedDriver(d.driver_id)}
                  className={`w-full text-left rounded-lg px-3 py-2.5 text-xs transition-all border ${
                    selectedDriver === d.driver_id
                      ? 'bg-blue-600/15 border-blue-500/30 text-blue-400'
                      : 'bg-surface-1 border-surface-3 hover:border-surface-4 text-slate-200'
                  }`}
                >
                  <div className="flex justify-between items-center">
                    <div>
                      <span className="font-medium">{d.driver_name}</span>
                      <span className="text-slate-500 ml-2 font-mono">{d.vehicle_plate}</span>
                      <span className="text-slate-500 ml-1">({d.vehicle_make_model})</span>
                    </div>
                    <div className="flex items-center gap-3">
                      {d.distance_to_pickup_km !== null && (
                        <span className="text-slate-400 font-mono">{d.distance_to_pickup_km} km away</span>
                      )}
                      {d.current_soc !== null && (
                        <span className={`font-mono ${d.current_soc > 50 ? 'text-green-400' : 'text-yellow-400'}`}>
                          ⚡ {d.current_soc}%
                        </span>
                      )}
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="flex justify-end gap-3 mt-6">
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button onClick={handleDispatch} disabled={saving || !selectedDriver}>
          {saving ? 'Dispatching...' : 'Dispatch to Driver'}
        </Button>
      </div>
    </Modal>
  );
}


// ─── Trip Actions Modal (advance status / cancel) ───

function TripActionsModal({ trip, onClose, onUpdated }: { trip: Trip; onClose: () => void; onUpdated: () => void }) {
  const [cancelling, setCancelling] = useState(false);
  const [cancelReason, setCancelReason] = useState('');
  const [saving, setSaving] = useState(false);

  const NEXT_STATUS: Record<string, { status: string; label: string }> = {
    dispatched: { status: 'driver_en_route', label: 'Mark Driver En Route' },
    driver_en_route: { status: 'in_progress', label: 'Start Trip (Rider Picked Up)' },
    in_progress: { status: 'completed', label: 'Complete Trip' },
  };

  const next = NEXT_STATUS[trip.status];

  const handleAdvance = async () => {
    if (!next) return;
    setSaving(true);
    try {
      await api.updateStatus(trip.id, next.status);
      toast.success(`Trip ${next.status === 'completed' ? 'completed' : 'updated'}`);
      onUpdated();
    } catch (err: any) {
      const msg = (() => { try { return JSON.parse(err.body)?.detail; } catch { return err.body || 'Failed'; } })();
      toast.error(msg);
    } finally { setSaving(false); }
  };

  const handleCancel = async () => {
    if (!cancelReason.trim()) return;
    setSaving(true);
    try {
      await api.cancel(trip.id, cancelReason);
      toast.success('Trip cancelled');
      onUpdated();
    } catch (err: any) {
      toast.error(err.body || 'Failed to cancel');
    } finally { setSaving(false); }
  };

  return (
    <Modal open onClose={onClose} title={`Trip #${trip.id} Actions`}>
      <div className="space-y-4">
        <div className="bg-surface-1 rounded-lg p-3 text-xs space-y-1">
          <div className="flex justify-between"><span className="text-slate-500">Status</span><TripStatusBadge status={trip.status} /></div>
          <div className="flex justify-between"><span className="text-slate-500">Driver</span><span>{trip.driver_name || '—'}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Vehicle</span><span className="font-mono">{trip.vehicle_plate || '—'}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Fare</span><span className="font-mono text-green-400">{formatNaira(trip.estimated_fare)}</span></div>
        </div>

        {!cancelling ? (
          <div className="space-y-2">
            {next && (
              <Button className="w-full" onClick={handleAdvance} disabled={saving}>
                {saving ? 'Updating...' : next.label}
              </Button>
            )}
            <Button variant="danger" className="w-full" onClick={() => setCancelling(true)}>
              Cancel Trip
            </Button>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
              A cancellation fee of ₦300 will be applied since this trip has been dispatched.
            </div>
            <Input
              label="Cancellation Reason"
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
              placeholder="Reason for cancellation..."
            />
            <div className="flex gap-2">
              <Button variant="secondary" className="flex-1" onClick={() => setCancelling(false)}>Back</Button>
              <Button variant="danger" className="flex-1" onClick={handleCancel} disabled={saving || !cancelReason.trim()}>
                {saving ? 'Cancelling...' : 'Confirm Cancel'}
              </Button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}
