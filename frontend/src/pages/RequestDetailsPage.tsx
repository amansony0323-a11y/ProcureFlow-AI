import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  Copy,
  FileText,
  ArrowLeft,
} from 'lucide-react';
import { formatINR, getPoPdfUrl, procureApi } from '../services/api';
import { AuditLog, PurchaseRequest } from '../types';
import { LoadingSpinner } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';
import { WorkflowTimeline } from '../components/WorkflowTimeline';

export const RequestDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [request, setRequest] = useState<PurchaseRequest | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Editable fields when in NEEDS_INFO
  const [editForm, setEditForm] = useState({
    item_name: '',
    quantity: '',
    department: '',
    estimated_unit_price: '',
    total_budget: '',
    business_justification: '',
  });

  const loadData = async () => {
    if (!id) return;
    try {
      setLoading(true);
      setError(null);
      const [pr, logs] = await Promise.all([procureApi.getRequest(id), procureApi.getRequestAudit(id)]);
      setRequest(pr);
      setAuditLogs(logs);
      setEditForm({
        item_name: pr.item_name || '',
        quantity: pr.quantity ? String(pr.quantity) : '',
        department: pr.department || '',
        estimated_unit_price: pr.estimated_unit_price ? String(pr.estimated_unit_price) : '',
        total_budget: pr.total_budget ? String(pr.total_budget) : '',
        business_justification: pr.business_justification || '',
      });
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load purchase request.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [id]);

  const handleRetry = async () => {
    if (!id) return;
    try {
      setBusy(true);
      await procureApi.retryRequest(id);
      await loadData();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Retry failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleRefreshQuotes = async () => {
    if (!id) return;
    try {
      setBusy(true);
      await procureApi.refreshQuotes(id);
      await loadData();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to refresh quotes.');
    } finally {
      setBusy(false);
    }
  };

  const handleSupplyMissingInfo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id) return;
    try {
      setBusy(true);
      setError(null);
      await procureApi.updateRequest(id, {
        item_name: editForm.item_name || undefined,
        quantity: editForm.quantity ? Number(editForm.quantity) : undefined,
        department: editForm.department || undefined,
        estimated_unit_price: editForm.estimated_unit_price ? Number(editForm.estimated_unit_price) : undefined,
        total_budget: editForm.total_budget ? Number(editForm.total_budget) : undefined,
        business_justification: editForm.business_justification || undefined,
      });
      await procureApi.processRequest(id);
      await loadData();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to update and resume workflow.');
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading purchase request details..." />;
  if (!request) return <div className="text-red-600">{error || 'Request not found'}</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <Link to="/requests" className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-800 mb-2">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to All Requests
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900">{request.title}</h1>
            <StatusBadge status={request.status} />
            <StatusBadge status={request.priority} />
          </div>
          <p className="text-xs text-slate-500 mt-1 font-mono">
            ID: {request.id} · Requester: {request.requester_name} · Department: {request.department || 'Unspecified'}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {request.status === 'FAILED' && (
            <button
              onClick={handleRetry}
              disabled={busy}
              className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700 disabled:opacity-50"
            >
              <RotateCcw className="w-4 h-4" />
              Safe Retry Workflow
            </button>
          )}
          {request.status === 'PENDING_APPROVAL' && (
            <Link
              to="/approvals"
              className="inline-flex items-center gap-2 px-4 py-2 bg-amber-600 text-white rounded-lg text-sm font-semibold hover:bg-amber-700"
            >
              Review in Approval Inbox
            </Link>
          )}
          {request.purchase_order && (
            <a
              href={getPoPdfUrl(request.purchase_order.id)}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 text-white rounded-lg text-sm font-semibold hover:bg-emerald-700"
            >
              <Download className="w-4 h-4" />
              Download PO PDF ({request.purchase_order.po_number})
            </a>
          )}
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800">{error}</div>
      )}

      <WorkflowTimeline status={request.status} />

      {/* Alerts / Escalations / Duplicate Banner */}
      {(request.duplicate_detected ||
        (request.policy_violations?.length || 0) > 0 ||
        (request.missing_fields?.length || 0) > 0 ||
        (request.escalation_reasons?.length || 0) > 0) && (
        <div className="bg-rose-50 border border-rose-200 rounded-xl p-5 space-y-2">
          <div className="flex items-center gap-2 text-sm font-bold text-rose-900">
            <ShieldAlert className="w-4 h-4" />
            <span>Policy Exceptions, Escalations & Validation Alerts</span>
          </div>
          {request.duplicate_detected && (
            <div className="flex items-center gap-2 text-sm text-amber-900 bg-amber-100/80 border border-amber-300 rounded-lg px-3 py-2">
              <Copy className="w-4 h-4 shrink-0" />
              <span>
                Duplicate detected against{' '}
                <Link to={`/requests/${request.duplicate_of_id}`} className="font-bold underline">
                  {request.duplicate_of_id}
                </Link>
                . Duplicate Purchase Order generation is blocked.
              </span>
            </div>
          )}
          {(request.missing_fields?.length || 0) > 0 && (
            <div className="text-sm text-amber-900">
              <span className="font-semibold">Missing Fields:</span> {request.missing_fields.join(', ')}
            </div>
          )}
          {request.policy_violations?.map((v, i) => (
            <div key={i} className="text-sm text-rose-800 flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{v}</span>
            </div>
          ))}
          {request.policy_warnings?.map((w, i) => (
            <div key={i} className="text-xs text-amber-800 flex items-start gap-2">
              <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      {/* NEEDS_INFO Resolution Form */}
      {request.status === 'NEEDS_INFO' && (
        <form onSubmit={handleSupplyMissingInfo} className="bg-amber-50 border border-amber-300 rounded-xl p-5 space-y-4">
          <h3 className="text-sm font-bold text-amber-900">Supply Missing Information to Resume Workflow</h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Item Name</label>
              <input
                type="text"
                value={editForm.item_name}
                onChange={(e) => setEditForm({ ...editForm, item_name: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Quantity</label>
              <input
                type="number"
                min="1"
                value={editForm.quantity}
                onChange={(e) => setEditForm({ ...editForm, quantity: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
              <input
                type="text"
                value={editForm.department}
                onChange={(e) => setEditForm({ ...editForm, department: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Estimated Unit Price (INR)</label>
              <input
                type="number"
                min="1"
                value={editForm.estimated_unit_price}
                onChange={(e) => setEditForm({ ...editForm, estimated_unit_price: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Total Budget (INR)</label>
              <input
                type="number"
                min="1"
                value={editForm.total_budget}
                onChange={(e) => setEditForm({ ...editForm, total_budget: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Business Justification</label>
              <input
                type="text"
                value={editForm.business_justification}
                onChange={(e) => setEditForm({ ...editForm, business_justification: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={busy}
            className="px-4 py-2 bg-amber-700 text-white rounded-lg text-sm font-semibold hover:bg-amber-800 disabled:opacity-50"
          >
            {busy ? 'Resuming...' : 'Save & Resume Workflow'}
          </button>
        </form>
      )}

      {/* Details & Summary Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Request Specifications</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 text-sm">
            <div>
              <div className="text-xs text-slate-500">Item</div>
              <div className="font-medium text-slate-900">{request.item_name || '—'}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Quantity</div>
              <div className="font-medium text-slate-900">{request.quantity ?? '—'}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Est. Unit Price</div>
              <div className="font-medium text-slate-900">{formatINR(request.estimated_unit_price)}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Est. Total Cost</div>
              <div className="font-bold text-slate-900">{formatINR(request.estimated_total_cost)}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Requested Budget</div>
              <div className="font-medium text-slate-900">{formatINR(request.total_budget)}</div>
            </div>
            <div>
              <div className="text-xs text-slate-500">Required Delivery</div>
              <div className="font-medium text-slate-900">{request.required_delivery_date || '—'}</div>
            </div>
          </div>
          {request.description && (
            <div className="pt-2 border-t border-slate-100">
              <div className="text-xs font-semibold text-slate-500">Description</div>
              <p className="text-sm text-slate-700 mt-0.5">{request.description}</p>
            </div>
          )}
          {request.business_justification && (
            <div>
              <div className="text-xs font-semibold text-slate-500">Business Justification</div>
              <p className="text-sm text-slate-700 mt-0.5">{request.business_justification}</p>
            </div>
          )}
          {request.ai_analysis && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 text-xs text-blue-900">
              <span className="font-semibold">Automated Evaluation Summary: </span>
              {request.ai_analysis}
            </div>
          )}
        </div>

        {/* PO & Approvals Card */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Approval & PO Status</h2>
          {request.purchase_order ? (
            <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-4 space-y-2">
              <div className="flex items-center gap-2 text-emerald-800 font-bold text-sm">
                <CheckCircle2 className="w-4 h-4" />
                <span>{request.purchase_order.po_number}</span>
              </div>
              <div className="text-xs text-emerald-900">Vendor: {request.purchase_order.vendor_name}</div>
              <div className="text-xs text-emerald-900">Amount: {formatINR(request.purchase_order.total_amount)}</div>
              <div className="text-xs text-emerald-900">Approved by: {request.purchase_order.approver_name}</div>
              <a
                href={getPoPdfUrl(request.purchase_order.id)}
                target="_blank"
                rel="noreferrer"
                className="mt-2 w-full inline-flex items-center justify-center gap-2 px-3 py-2 bg-emerald-700 text-white rounded-lg text-xs font-semibold hover:bg-emerald-800"
              >
                <Download className="w-3.5 h-3.5" /> Download Simulated PO PDF
              </a>
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              No Purchase Order issued yet. Human approval is mandatory before PO generation.
            </p>
          )}

          {request.approvals.length > 0 && (
            <div className="space-y-2 pt-2 border-t border-slate-100">
              <div className="text-xs font-semibold text-slate-600">Approval Decisions</div>
              {request.approvals.map((a) => (
                <div key={a.id} className="text-xs bg-slate-50 border border-slate-200 rounded-lg p-2.5">
                  <div className="flex items-center justify-between font-semibold">
                    <span>{a.approver_name} ({a.approver_role})</span>
                    <StatusBadge status={a.decision} />
                  </div>
                  <p className="text-slate-600 mt-1">{a.comments}</p>
                </div>
              ))}
            </div>
          )}

          {request.documents.length > 0 && (
            <div className="space-y-2 pt-2 border-t border-slate-100">
              <div className="text-xs font-semibold text-slate-600">Attached Documents</div>
              {request.documents.map((d) => (
                <div key={d.id} className="flex items-center justify-between text-xs bg-slate-50 p-2 rounded border border-slate-200">
                  <span className="flex items-center gap-1.5 font-medium truncate">
                    <FileText className="w-3.5 h-3.5 text-blue-600" />
                    {d.file_name}
                  </span>
                  <span className="text-slate-500">{d.extraction_source}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Vendor Quotations Table */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-slate-900">Vendor Quotations & Deterministic Scoring</h2>
          {!['APPROVED', 'PO_GENERATED', 'REJECTED'].includes(request.status) && (
            <button
              onClick={handleRefreshQuotes}
              disabled={busy}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 text-slate-700 rounded-lg text-xs font-semibold hover:bg-slate-200"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh Quotes
            </button>
          )}
        </div>
        {request.quotes.length === 0 ? (
          <p className="text-sm text-slate-500 py-4">No vendor quotations recorded for this request yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold uppercase text-slate-500">
                  <th className="py-2.5 px-3">Vendor</th>
                  <th className="py-2.5 px-3">Unit Price</th>
                  <th className="py-2.5 px-3">Total Price</th>
                  <th className="py-2.5 px-3">Delivery</th>
                  <th className="py-2.5 px-3">Rating</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Score</th>
                  <th className="py-2.5 px-3">Evaluation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {request.quotes.map((q) => (
                  <tr key={q.id} className={q.is_recommended ? 'bg-emerald-50/60' : ''}>
                    <td className="py-3 px-3 font-semibold text-slate-900">
                      {q.vendor_name}
                      {q.is_recommended && (
                        <span className="ml-2 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-600 text-white">
                          RECOMMENDED
                        </span>
                      )}
                      {q.is_flagged_suspicious && (
                        <span className="ml-2 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-600 text-white">
                          SUSPICIOUS
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-3">{formatINR(q.unit_price)}</td>
                    <td className="py-3 px-3 font-semibold">{formatINR(q.total_price)}</td>
                    <td className="py-3 px-3">{q.delivery_days} days</td>
                    <td className="py-3 px-3">{q.vendor_rating} / 5.0</td>
                    <td className="py-3 px-3"><StatusBadge status={q.vendor_status} /></td>
                    <td className="py-3 px-3 font-bold text-blue-700">{q.total_score}</td>
                    <td className="py-3 px-3 text-xs text-slate-600 max-w-xs">
                      {q.suspicion_reason || q.recommendation_reason}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Audit Trail */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900 mb-4">Immutable Request Audit Trail</h2>
        <div className="space-y-3">
          {auditLogs.map((log) => (
            <div key={log.id} className="flex items-start justify-between gap-4 text-xs border-l-2 border-blue-500 pl-3 py-1">
              <div>
                <div className="font-semibold text-slate-900">
                  {log.event_type} <span className="text-slate-500 font-normal">by {log.actor}</span>
                </div>
                <div className="text-slate-600 mt-0.5">{log.description}</div>
              </div>
              <div className="text-slate-400 whitespace-nowrap">
                {new Date(log.created_at).toLocaleString()}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
