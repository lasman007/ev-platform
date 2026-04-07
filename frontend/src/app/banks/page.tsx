'use client';

import { useState, useCallback, useEffect } from 'react';
import { banks as api, VerifiedCustomer, VerifiedCustomerListResponse } from '@/lib/api';
import { useApiData } from '@/hooks/use-api-data';
import { PageHeader } from '@/components/layout/app-shell';
import {
  Button, Input, Select, TableSkeleton, EmptyState, ErrorState, StatusBadge
} from '@/components/ui/shared';
import { useAuth } from '@/lib/auth-context';

// Bank filter options (you can fetch these dynamically from API)
const BANK_FILTER_OPTIONS = [
  { value: '', label: 'All Banks' },
  { value: '1', label: 'Access Bank' },
  { value: '2', label: 'GTBank' },
  { value: '3', label: 'UBA' },
  { value: '4', label: 'Zenith Bank' },
];

export default function BanksPage() {
  const { user } = useAuth();
  const [search, setSearch] = useState('');
  const [bankFilter, setBankFilter] = useState('');
  const [page, setPage] = useState(0);
  const [stats, setStats] = useState<any>(null);
  const pageSize = 20;

  // Fetch verified customers
  const { data, loading, error, refetch } = useApiData<VerifiedCustomerListResponse>(
    useCallback(
      () => api.list({ 
        skip: page * pageSize, 
        limit: pageSize, 
        bank_id: bankFilter ? parseInt(bankFilter) : undefined, 
        search: search || undefined 
      }),
      [page, bankFilter, search]
    )
  );

  // Fetch stats
  useEffect(() => {
    const fetchStats = async () => {
      try {
        const statsData = await api.getStats();
        setStats(statsData);
      } catch (err) {
        console.error('Failed to fetch stats:', err);
      }
    };
    fetchStats();
  }, []);

  const customers = data?.customers || [];
  const total = data?.total || 0;

  return (
    <div>
      <PageHeader
        title="Verified Bank Customers"
        subtitle={
          stats 
            ? `${stats.total_verified} verified customers • ${stats.total_pending} pending verification`
            : "Customers that passed bank due diligence"
        }
        actions={null} // No add button - admin doesn't add customers directly
      />

      {/* Stats Cards */}
      {stats && (
        <div className="px-6 py-4 grid grid-cols-1 md:grid-cols-3 gap-4 border-b border-surface-3">
          <div className="bg-surface-1 rounded-lg p-4 border border-surface-3">
            <div className="text-2xl font-bold text-green-500">{stats.total_verified}</div>
            <div className="text-xs text-slate-500">Verified Customers</div>
          </div>
          <div className="bg-surface-1 rounded-lg p-4 border border-surface-3">
            <div className="text-2xl font-bold text-yellow-500">{stats.total_pending}</div>
            <div className="text-xs text-slate-500">Pending Verification</div>
          </div>
          <div className="bg-surface-1 rounded-lg p-4 border border-surface-3">
            <div className="text-2xl font-bold text-blue-500">{stats.by_bank?.length || 0}</div>
            <div className="text-xs text-slate-500">Partner Banks</div>
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="px-6 py-3 flex items-center gap-3 border-b border-surface-3">
        <input
          type="text"
          placeholder="Search by name or phone..."
          value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(0); }}
          className="w-80 rounded-lg border border-surface-3 bg-surface-1 px-3 py-2 text-sm text-slate-200 outline-none placeholder:text-slate-600 focus:border-blue-500/50"
        />
        <select
          value={bankFilter}
          onChange={(e) => { setBankFilter(e.target.value); setPage(0); }}
          className="rounded-lg border border-surface-3 bg-surface-1 px-3 py-2 text-sm text-slate-200 outline-none"
        >
          {BANK_FILTER_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      </div>

      {/* Table */}
      <div className="p-6">
        {error ? (
          <ErrorState message={error} onRetry={refetch} />
        ) : loading ? (
          <TableSkeleton rows={8} cols={6} />
        ) : !customers.length ? (
          <EmptyState 
            message="No verified customers found" 
            icon="🏦" 
            description="Customers that pass bank due diligence will appear here"
          />
        ) : (
          <>
            <div className="rounded-xl border border-surface-3 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="bg-surface-2">
                      {['Customer Name', 'Phone', 'Email', 'Bank', 'Onboarded By', 'Verified By', 'Verification Date', 'Status'].map((h) => (
                        <th key={h} className="px-4 py-3 text-left font-medium text-[11px] uppercase tracking-wider text-slate-500 border-b border-surface-3">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {customers.map((customer: VerifiedCustomer) => (
                      <tr key={customer.id} className="border-b border-surface-3/50 hover:bg-surface-2/50 transition-colors">
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-200">
                            {customer.first_name} {customer.last_name}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-slate-400 font-mono">{customer.phone}</td>
                        <td className="px-4 py-3 text-slate-400">{customer.email || '—'}</td>
                        <td className="px-4 py-3">
                          <span className="px-2 py-1 rounded text-xs bg-blue-500/10 text-blue-400 border border-blue-500/20">
                            {customer.bank_name}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-slate-300 text-xs">{customer.onboarded_by}</td>
                        <td className="px-4 py-3 text-slate-300 text-xs">
                          {customer.verified_by || '—'}
                        </td>
                        <td className="px-4 py-3 text-slate-500 text-xs">
                          {customer.verification_date 
                            ? new Date(customer.verification_date).toLocaleDateString() 
                            : '—'}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status="success" />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Pagination */}
            {total > 0 && (
              <div className="flex items-center justify-between mt-4">
                <span className="text-xs text-slate-500">
                  Showing {page * pageSize + 1}–{Math.min((page + 1) * pageSize, total)} of {total}
                </span>
                <div className="flex gap-2">
                  <Button 
                    variant="secondary" 
                    size="sm" 
                    onClick={() => setPage(Math.max(0, page - 1))} 
                    disabled={page === 0}
                  >
                    Previous
                  </Button>
                  <Button 
                    variant="secondary" 
                    size="sm" 
                    onClick={() => setPage(page + 1)} 
                    disabled={(page + 1) * pageSize >= total}
                  >
                    Next
                  </Button>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {/* Bank Stats Section */}
      {stats && stats.by_bank && stats.by_bank.length > 0 && (
        <div className="px-6 py-6 border-t border-surface-3">
          <h3 className="text-sm font-medium text-slate-300 mb-3">Verified Customers by Bank</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {stats.by_bank.map((bank: any) => (
              <div key={bank.bank_name} className="bg-surface-1 rounded-lg p-3 border border-surface-3">
                <div className="text-xs text-slate-500">{bank.bank_name}</div>
                <div className="text-lg font-bold text-green-500">{bank.verified}</div>
                <div className="text-xs text-slate-500">Verified</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}