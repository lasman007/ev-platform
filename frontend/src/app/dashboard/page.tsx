'use client';

import { useCallback } from 'react';
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { tracking, vehicles as vehiclesApi, drivers as driversApi, FleetOverview, VehicleStats, DriverStats } from '@/lib/api';
import { useApiData, usePolling } from '@/hooks/use-api-data';
import { PageHeader } from '@/components/layout/app-shell';
import { KPICard, SocBar, StatusBadge, Skeleton, ErrorState } from '@/components/ui/shared';

const PIE_COLORS = ['#22c55e', '#3b82f6', '#eab308', '#f97316', '#ef4444'];
const BAR_COLORS = ['#ef4444', '#f97316', '#eab308', '#22c55e', '#22c55e'];

const TOOLTIP_STYLE = {
  contentStyle: {
    background: '#0f172a',
    border: '1px solid #334155',
    borderRadius: 10,
    color: '#e2e8f0',
    fontSize: 12,
    fontFamily: 'IBM Plex Sans',
  },
};

export default function DashboardPage() {
  const overview = useApiData<FleetOverview>(
    useCallback(() => tracking.fleetOverview(), [])
  );
  const vStats = useApiData<VehicleStats>(
    useCallback(() => vehiclesApi.stats(), [])
  );
  const dStats = useApiData<DriverStats>(
    useCallback(() => driversApi.stats(), [])
  );

  // Also fetch the full vehicle list for SoC distribution
  const vehicleList = useApiData(
    useCallback(() => vehiclesApi.list({ limit: 200 }), [])
  );

  // Auto-refresh every 30 seconds
  usePolling(overview.refetch, 30000);

  const ov = overview.data;
  const vs = vStats.data;

  // Build charts data
  const pieData = vs
    ? [
        { name: 'Available', value: vs.available },
        { name: 'In Service', value: vs.in_service },
        { name: 'Charging', value: vs.charging },
        { name: 'Maintenance', value: vs.maintenance },
        { name: 'Out of Service', value: vs.out_of_service },
      ].filter((d) => d.value > 0)
    : [];

  const socBuckets = (() => {
    const buckets = [
      { name: '0–20%', count: 0 },
      { name: '21–40%', count: 0 },
      { name: '41–60%', count: 0 },
      { name: '61–80%', count: 0 },
      { name: '81–100%', count: 0 },
    ];
    vehicleList.data?.vehicles?.forEach((v) => {
      if (v.current_soc !== null) {
        const idx = Math.min(Math.floor(v.current_soc / 20), 4);
        buckets[idx].count++;
      }
    });
    return buckets;
  })();

  const lowBatteryVehicles = vehicleList.data?.vehicles?.filter(
    (v) => v.current_soc !== null && v.current_soc < 20
  ) || [];

  if (overview.error) {
    return (
      <div>
        <PageHeader title="Dashboard" />
        <div className="p-6">
          <ErrorState message={overview.error} onRetry={overview.refetch} />
        </div>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Fleet Overview"
        subtitle={ov ? `${ov.total_vehicles} vehicles · ${ov.active_drivers} active drivers` : undefined}
        actions={
          <div className="flex items-center gap-3">
            <div className="text-[11px] px-2.5 py-1 rounded-full bg-green-500/10 text-green-400 border border-green-500/20 font-medium animate-pulse-dot">
              ● Live
            </div>
            <span className="text-xs text-slate-500 font-mono">
              {new Date().toLocaleTimeString('en-NG', { hour: '2-digit', minute: '2-digit' })} WAT
            </span>
          </div>
        }
      />

      <div className="p-6 space-y-6">
        {/* KPI Row */}
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          {overview.loading ? (
            Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="rounded-xl border border-surface-3 bg-surface-2 p-5">
                <Skeleton className="h-3 w-20 mb-3" />
                <Skeleton className="h-8 w-16 mb-2" />
                <Skeleton className="h-3 w-24" />
              </div>
            ))
          ) : ov ? (
            <>
              <KPICard title="Total Fleet" value={ov.total_vehicles}
                subtitle={`${ov.vehicles_in_service} active now`} icon="🚗" accentColor="#3b82f6" />
              <KPICard title="In Service" value={ov.vehicles_in_service}
                subtitle={`${Math.round((ov.vehicles_in_service / Math.max(ov.total_vehicles, 1)) * 100)}% utilization`}
                icon="🛣" accentColor="#22c55e" />
              <KPICard title="Charging" value={ov.vehicles_charging} icon="🔋" accentColor="#eab308" />
              <KPICard title="Avg Fleet SoC" value={ov.average_fleet_soc !== null ? `${ov.average_fleet_soc}%` : '—'}
                subtitle={`${lowBatteryVehicles.length} below 20%`} icon="⚡"
                accentColor={(ov.average_fleet_soc ?? 0) > 50 ? '#22c55e' : '#ef4444'} />
              <KPICard title="Active Drivers" value={ov.active_drivers}
                subtitle={`of ${ov.total_drivers} total`} icon="👤" accentColor="#8b5cf6" />
            </>
          ) : null}
        </div>

        {/* Charts Row */}
        <div className="grid lg:grid-cols-2 gap-6">
          {/* Fleet Status Pie */}
          <div className="rounded-xl border border-surface-3 bg-surface-2 p-5">
            <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-slate-500 mb-4">Fleet Status</p>
            {pieData.length > 0 ? (
              <>
                <ResponsiveContainer width="100%" height={220}>
                  <PieChart>
                    <Pie data={pieData} cx="50%" cy="50%" innerRadius={60} outerRadius={85} paddingAngle={3} dataKey="value">
                      {pieData.map((_, i) => <Cell key={i} fill={PIE_COLORS[i]} />)}
                    </Pie>
                    <Tooltip {...TOOLTIP_STYLE} />
                  </PieChart>
                </ResponsiveContainer>
                <div className="flex flex-wrap gap-3 mt-3 justify-center">
                  {pieData.map((d, i) => (
                    <div key={d.name} className="flex items-center gap-1.5 text-xs text-slate-400">
                      <div className="w-2.5 h-2.5 rounded-full" style={{ background: PIE_COLORS[i] }} />
                      {d.name} ({d.value})
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="h-[220px] flex items-center justify-center">
                <Skeleton className="w-40 h-40 rounded-full" />
              </div>
            )}
          </div>

          {/* Battery Distribution */}
          <div className="rounded-xl border border-surface-3 bg-surface-2 p-5">
            <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-slate-500 mb-4">Battery Distribution</p>
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={socBuckets}>
                <XAxis dataKey="name" tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#64748b', fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip {...TOOLTIP_STYLE} />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {socBuckets.map((_, i) => <Cell key={i} fill={BAR_COLORS[i]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Low Battery Alerts */}
        {lowBatteryVehicles.length > 0 && (
          <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-5">
            <p className="text-xs font-bold uppercase tracking-widest text-red-400 mb-3">
              ⚠ Low Battery Alerts — {lowBatteryVehicles.length} vehicles
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
              {lowBatteryVehicles.map((v) => (
                <div key={v.id} className="flex items-center justify-between rounded-lg px-3 py-2.5 bg-surface-2 border border-surface-3">
                  <div>
                    <span className="text-xs font-medium text-slate-200">{v.plate_number}</span>
                    <span className="text-xs text-slate-500 ml-2">{v.make} {v.model}</span>
                  </div>
                  <SocBar value={v.current_soc} />
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
