import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, FilePlus2, AlertTriangle, Copy } from 'lucide-react';
import { formatINR, procureApi } from '../services/api';
import { PurchaseRequest } from '../types';
import { EmptyState, LoadingSpinner } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';

export const RequestsListPage: React.FC = () => {
  const [requests, setRequests] = useState<PurchaseRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [search, setSearch] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      const data = await procureApi.listRequests({
        status: statusFilter,
        search: search || undefined,
      });
      setRequests(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">All Purchase Requests</h1>
          <p className="text-sm text-slate-500 mt-1">Track every request across validation, quoting, approval, and PO issuance.</p>
        </div>
        <Link
          to="/requests/new"
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700"
        >
          <FilePlus2 className="w-4 h-4" />
          New Request
        </Link>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && load()}
            placeholder="Search by ID, title, item, or requester..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500 outline-none"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="ALL">All Statuses</option>
          <option value="PENDING_APPROVAL">PENDING APPROVAL</option>
          <option value="PO_GENERATED">PO GENERATED</option>
          <option value="NEEDS_INFO">NEEDS INFO</option>
          <option value="FAILED">FAILED</option>
          <option value="REJECTED">REJECTED</option>
        </select>
        <button
          onClick={load}
          className="px-4 py-2 bg-slate-900 text-white rounded-lg text-sm font-medium hover:bg-slate-800"
        >
          Search
        </button>
      </div>

      {loading ? (
        <LoadingSpinner />
      ) : requests.length === 0 ? (
        <EmptyState
          title="No matching purchase requests"
          description="Try clearing your filters or create a new purchase request."
        />
      ) : (
        <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3 px-4">Request ID</th>
                <th className="py-3 px-4">Title & Item</th>
                <th className="py-3 px-4">Department</th>
                <th className="py-3 px-4">Est. Total</th>
                <th className="py-3 px-4">Flags</th>
                <th className="py-3 px-4">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {requests.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50">
                  <td className="py-3.5 px-4 font-mono text-xs font-semibold text-blue-700">
                    <Link to={`/requests/${r.id}`} className="hover:underline">
                      {r.id}
                    </Link>
                  </td>
                  <td className="py-3.5 px-4">
                    <Link to={`/requests/${r.id}`} className="font-medium text-slate-900 hover:text-blue-700 block">
                      {r.title}
                    </Link>
                    <span className="text-xs text-slate-500">
                      {r.item_name || 'Missing item'} · Qty {r.quantity ?? '—'} · {r.requester_name}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 text-slate-600">{r.department || '—'}</td>
                  <td className="py-3.5 px-4 font-semibold text-slate-900">{formatINR(r.estimated_total_cost)}</td>
                  <td className="py-3.5 px-4">
                    <div className="flex flex-wrap gap-1">
                      {r.duplicate_detected && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-amber-100 text-amber-800">
                          <Copy className="w-3 h-3" /> Duplicate
                        </span>
                      )}
                      {(r.policy_violations?.length || 0) > 0 && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-rose-100 text-rose-800">
                          <AlertTriangle className="w-3 h-3" /> Policy
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="py-3.5 px-4">
                    <StatusBadge status={r.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
