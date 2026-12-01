import React, { useEffect, useState } from 'react';
import { RefreshCw, Star, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { formatINR, procureApi } from '../services/api';
import { PurchaseRequest, Vendor } from '../types';
import { EmptyState, LoadingSpinner } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';

export const VendorQuotationsPage: React.FC = () => {
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [requests, setRequests] = useState<PurchaseRequest[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [vList, reqList] = await Promise.all([procureApi.listVendors(), procureApi.listRequests()]);
      setVendors(vList);
      setRequests(reqList);
      if (!selectedId && reqList.length > 0) {
        const withQuotes = reqList.find((r) => r.quotes && r.quotes.length > 0) || reqList[0];
        setSelectedId(withQuotes.id);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const selectedRequest = requests.find((r) => r.id === selectedId);

  const handleRefreshQuotes = async () => {
    if (!selectedRequest) return;
    try {
      setRefreshing(true);
      await procureApi.refreshQuotes(selectedRequest.id);
      await loadAll();
    } finally {
      setRefreshing(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading vendor quotations..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Vendor Quotations & Scoring</h1>
          <p className="text-sm text-slate-500 mt-1">
            Transparent deterministic scoring: 45% Price · 25% Delivery Speed · 20% Supplier Rating · 10% Policy Compliance.
          </p>
        </div>
      </div>

      {/* Registered Simulated Vendors */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {vendors.map((v) => (
          <div key={v.id} className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="font-semibold text-slate-900">{v.name}</h3>
                <p className="text-xs text-slate-500">{v.email}</p>
              </div>
              <StatusBadge status={v.status} />
            </div>
            <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
              <div>
                <div className="text-slate-500">Std Unit Price</div>
                <div className="font-semibold text-slate-900">{formatINR(v.standard_unit_price)}</div>
              </div>
              <div>
                <div className="text-slate-500">Delivery</div>
                <div className="font-semibold text-slate-900">{v.standard_delivery_days} days</div>
              </div>
              <div>
                <div className="text-slate-500">Rating</div>
                <div className="font-semibold text-slate-900 inline-flex items-center gap-1">
                  <Star className="w-3.5 h-3.5 text-amber-500 fill-amber-500" />
                  {v.rating}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Side-by-Side Comparison */}
      {requests.length === 0 ? (
        <EmptyState
          title="No purchase requests to compare"
          description="Submit a purchase request first to generate and compare simulated vendor quotations."
        />
      ) : (
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <label className="text-xs font-semibold text-slate-600 uppercase">Select Request:</label>
              <select
                value={selectedId}
                onChange={(e) => setSelectedId(e.target.value)}
                className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white min-w-[280px]"
              >
                {requests.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.id} — {r.title} ({r.status})
                  </option>
                ))}
              </select>
            </div>
            {selectedRequest && !['APPROVED', 'PO_GENERATED', 'REJECTED'].includes(selectedRequest.status) && (
              <button
                onClick={handleRefreshQuotes}
                disabled={refreshing}
                className="inline-flex items-center gap-2 px-3.5 py-2 bg-blue-50 text-blue-700 border border-blue-200 rounded-lg text-xs font-semibold hover:bg-blue-100"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
                Re-query Vendor API
              </button>
            )}
          </div>

          {!selectedRequest || selectedRequest.quotes.length === 0 ? (
            <p className="text-sm text-slate-500 py-8 text-center">
              No quotations attached to this request (status: {selectedRequest?.status}).
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold uppercase text-slate-500">
                    <th className="py-3 px-4">Vendor & Ref</th>
                    <th className="py-3 px-4">Unit Price</th>
                    <th className="py-3 px-4">Total Price</th>
                    <th className="py-3 px-4">Delivery</th>
                    <th className="py-3 px-4">Rating</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4">Score Breakdown</th>
                    <th className="py-3 px-4">Total Score</th>
                    <th className="py-3 px-4">Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {selectedRequest.quotes.map((q) => (
                    <tr key={q.id} className={q.is_recommended ? 'bg-emerald-50/70' : ''}>
                      <td className="py-3.5 px-4">
                        <div className="font-semibold text-slate-900">{q.vendor_name}</div>
                        <div className="text-xs font-mono text-slate-500">{q.quote_reference}</div>
                      </td>
                      <td className="py-3.5 px-4">{formatINR(q.unit_price)}</td>
                      <td className="py-3.5 px-4 font-semibold text-slate-900">{formatINR(q.total_price)}</td>
                      <td className="py-3.5 px-4">{q.delivery_days} days</td>
                      <td className="py-3.5 px-4">{q.vendor_rating} / 5.0</td>
                      <td className="py-3.5 px-4"><StatusBadge status={q.vendor_status} /></td>
                      <td className="py-3.5 px-4 text-xs text-slate-600">
                        P:{q.price_score} · D:{q.delivery_score} · R:{q.rating_score} · C:{q.compliance_score}
                      </td>
                      <td className="py-3.5 px-4 font-bold text-blue-700 text-base">{q.total_score}</td>
                      <td className="py-3.5 px-4 text-xs max-w-xs">
                        {q.is_recommended ? (
                          <div className="text-emerald-800 font-medium flex items-start gap-1.5">
                            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5 text-emerald-600" />
                            <span>{q.recommendation_reason}</span>
                          </div>
                        ) : q.is_flagged_suspicious ? (
                          <div className="text-rose-700 font-medium flex items-start gap-1.5">
                            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                            <span>{q.suspicion_reason}</span>
                          </div>
                        ) : (
                          <span className="text-slate-500">{q.recommendation_reason}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
