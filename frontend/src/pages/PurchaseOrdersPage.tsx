import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, FileText, ExternalLink } from 'lucide-react';
import { formatINR, getPoPdfUrl, procureApi } from '../services/api';
import { PurchaseOrder } from '../types';
import { EmptyState, LoadingSpinner } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';

export const PurchaseOrdersPage: React.FC = () => {
  const [pos, setPos] = useState<PurchaseOrder[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    procureApi
      .listPurchaseOrders()
      .then(setPos)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner label="Loading Purchase Orders..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Purchase Orders</h1>
        <p className="text-sm text-slate-500 mt-1">
          Simulated Purchase Orders generated deterministically only after authorized human approval. One PO maximum per request.
        </p>
      </div>

      {pos.length === 0 ? (
        <EmptyState
          icon={<FileText className="w-6 h-6" />}
          title="No Purchase Orders generated yet"
          description="Approve a purchase request in the Approval Inbox to automatically generate a PDF Purchase Order."
          action={
            <Link
              to="/approvals"
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700"
            >
              Go to Approval Inbox
            </Link>
          }
        />
      ) : (
        <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3 px-4">PO Number</th>
                <th className="py-3 px-4">Request</th>
                <th className="py-3 px-4">Vendor</th>
                <th className="py-3 px-4">Item & Qty</th>
                <th className="py-3 px-4">Total Amount</th>
                <th className="py-3 px-4">Approver</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">PDF Document</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {pos.map((po) => (
                <tr key={po.id} className="hover:bg-slate-50">
                  <td className="py-3.5 px-4 font-mono font-bold text-slate-900">{po.po_number}</td>
                  <td className="py-3.5 px-4 font-mono text-xs">
                    <Link to={`/requests/${po.request_id}`} className="text-blue-700 hover:underline inline-flex items-center gap-1">
                      {po.request_id} <ExternalLink className="w-3 h-3" />
                    </Link>
                  </td>
                  <td className="py-3.5 px-4 font-medium text-slate-800">{po.vendor_name}</td>
                  <td className="py-3.5 px-4 text-slate-600">
                    {po.item_name} <span className="text-xs text-slate-400">× {po.quantity}</span>
                  </td>
                  <td className="py-3.5 px-4 font-semibold text-emerald-700">{formatINR(po.total_amount)}</td>
                  <td className="py-3.5 px-4 text-slate-600">{po.approver_name}</td>
                  <td className="py-3.5 px-4"><StatusBadge status={po.status} /></td>
                  <td className="py-3.5 px-4 text-right">
                    <a
                      href={getPoPdfUrl(po.id)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 text-white rounded-lg text-xs font-semibold hover:bg-blue-700"
                    >
                      <Download className="w-3.5 h-3.5" />
                      Download PDF
                    </a>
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
