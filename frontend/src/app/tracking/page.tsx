'use client';

import { useState, useCallback, useEffect, useRef } from 'react';
import dynamic from 'next/dynamic';
import { tracking, VehicleLocation } from '@/lib/api';
import { useApiData, usePolling } from '@/hooks/use-api-data';
import { PageHeader } from '@/components/layout/app-shell';
import { StatusBadge, SocBar, Button, Skeleton } from '@/components/ui/shared';

// Dynamic import for Leaflet (SSR incompatible)
const FleetMap = dynamic(() => import('@/components/tracking/fleet-map'), { ssr: false });

export default function TrackingPage() {
  const [selectedVehicle, setSelectedVehicle] = useState<number | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [wsConnected, setWsConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  // Initial fetch via REST
  const { data: locations, loading, refetch } = useApiData<VehicleLocation[]>(
    useCallback(() => tracking.fleetLocations(), [])
  );

  // WebSocket for live updates
  const [liveLocations, setLiveLocations] = useState<VehicleLocation[] | null>(null);

  useEffect(() => {
    const ws = tracking.connectWebSocket((msg) => {
      if (msg.type === 'fleet_update' && msg.vehicles) {
        setLiveLocations(msg.vehicles.map((v: any) => ({
          vehicle_id: v.vehicle_id,
          plate_number: v.plate_number,
          make: '', model: '',
          status: v.status,
          latitude: v.lat,
          longitude: v.lng,
          speed_kmh: v.speed,
          soc_percent: v.soc,
          heading: v.heading,
          is_charging: v.charging,
          driver_name: null,
          last_update: v.timestamp,
        })));
        setWsConnected(true);
      }
    });
    wsRef.current = ws;

    return () => {
      ws?.close();
    };
  }, []);

  // Fallback: poll REST every 15s if WebSocket isn't connected
  usePolling(refetch, 15000, !wsConnected);

  // Use WebSocket data if available, otherwise REST
  const displayLocations = liveLocations || locations || [];

  const filteredLocations = statusFilter
    ? displayLocations.filter((l) => l.status === statusFilter)
    : displayLocations;

  const selected = selectedVehicle
    ? displayLocations.find((l) => l.vehicle_id === selectedVehicle) || null
    : null;

  const statusCounts = displayLocations.reduce((acc, l) => {
    acc[l.status] = (acc[l.status] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);

  return (
    <div className="h-screen flex flex-col">
      <PageHeader
        title="Live Fleet Map"
        subtitle={`${displayLocations.length} vehicles tracked`}
        actions={
          <div className="flex items-center gap-3">
            <div className={`text-[11px] px-2.5 py-1 rounded-full font-medium ${
              wsConnected
                ? 'bg-green-500/10 text-green-400 border border-green-500/20'
                : 'bg-yellow-500/10 text-yellow-400 border border-yellow-500/20'
            }`}>
              {wsConnected ? '● WebSocket Live' : '● REST Polling'}
            </div>
          </div>
        }
      />

      <div className="flex-1 flex overflow-hidden">
        {/* Map — always mounted so Leaflet can initialize while data loads */}
        <div className="flex-1 relative">
          <FleetMap
            vehicles={filteredLocations}
            selectedId={selectedVehicle}
            onSelect={setSelectedVehicle}
          />
          {loading && !displayLocations.length && (
            <div className="absolute inset-0 bg-surface-1/80 flex items-center justify-center z-20 pointer-events-none">
              <div className="text-sm text-slate-500 animate-pulse">Loading fleet positions...</div>
            </div>
          )}
        </div>

        {/* Side panel */}
        <div className="w-80 border-l border-surface-3 bg-surface-1 flex flex-col overflow-hidden">
          {/* Status filters */}
          <div className="p-3 border-b border-surface-3 space-y-2">
            <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">Filter by Status</p>
            <div className="flex flex-wrap gap-1.5">
              <button
                onClick={() => setStatusFilter('')}
                className={`px-2.5 py-1 rounded-full text-[11px] font-medium transition-all ${
                  !statusFilter ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30' : 'text-slate-500 hover:text-slate-300 border border-transparent'
                }`}
              >
                All ({displayLocations.length})
              </button>
              {Object.entries(statusCounts).map(([status, count]) => (
                <button
                  key={status}
                  onClick={() => setStatusFilter(statusFilter === status ? '' : status)}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-medium transition-all ${
                    statusFilter === status ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30' : 'text-slate-500 hover:text-slate-300 border border-transparent'
                  }`}
                >
                  {status.replace('_', ' ')} ({count})
                </button>
              ))}
            </div>
          </div>

          {/* Selected vehicle detail */}
          {selected && (
            <div className="p-4 border-b border-surface-3 bg-surface-2">
              <div className="flex items-center justify-between mb-2">
                <span className="font-mono font-bold text-sm text-slate-200">{selected.plate_number}</span>
                <button onClick={() => setSelectedVehicle(null)} className="text-slate-500 hover:text-slate-300 text-sm">&times;</button>
              </div>
              <div className="text-xs text-slate-400 mb-2">{selected.make} {selected.model}</div>
              <div className="space-y-2">
                <div className="flex justify-between text-xs">
                  <span className="text-slate-500">Status</span>
                  <StatusBadge status={selected.status} />
                </div>
                <div className="flex justify-between text-xs">
                  <span className="text-slate-500">Battery</span>
                  <SocBar value={selected.soc_percent} />
                </div>
                <div className="flex justify-between text-xs">
                  <span className="text-slate-500">Speed</span>
                  <span className="text-slate-300 font-mono">{selected.speed_kmh ?? 0} km/h</span>
                </div>
                {selected.driver_name && (
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-500">Driver</span>
                    <span className="text-slate-300">{selected.driver_name}</span>
                  </div>
                )}
                <div className="flex justify-between text-xs">
                  <span className="text-slate-500">Charging</span>
                  <span className={selected.is_charging ? 'text-yellow-400' : 'text-slate-500'}>{selected.is_charging ? 'Yes' : 'No'}</span>
                </div>
              </div>
            </div>
          )}

          {/* Vehicle list */}
          <div className="flex-1 overflow-y-auto">
            {filteredLocations.map((v) => (
              <button
                key={v.vehicle_id}
                onClick={() => setSelectedVehicle(v.vehicle_id === selectedVehicle ? null : v.vehicle_id)}
                className={`w-full px-3 py-2.5 text-left border-b border-surface-3/50 transition-all hover:bg-surface-2 ${
                  v.vehicle_id === selectedVehicle ? 'bg-surface-2 border-l-2 border-l-blue-500' : ''
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-medium text-slate-200">{v.plate_number}</span>
                  <SocBar value={v.soc_percent} showLabel={false} />
                </div>
                <div className="flex items-center gap-2 mt-1">
                  <StatusBadge status={v.status} />
                  {v.speed_kmh !== null && v.speed_kmh > 0 && (
                    <span className="text-[10px] text-slate-500 font-mono">{v.speed_kmh} km/h</span>
                  )}
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
