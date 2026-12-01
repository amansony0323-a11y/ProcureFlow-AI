import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, XCircle, HelpCircle, ShieldAlert, Lock, ArrowRight } from 'lucide-react';
import { formatINR, procureApi } from '../services/api';
import { PurchaseRequest } from '../types';
import { useDemoRole } from '../context/DemoContext';
import { EmptyState, LoadingSpinner } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';

export const ApprovalInboxPage: React.FC = () => {
  const { role, userName } = useDemoRole();
  const [requests, setRequests] = useState<PurchaseRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [commentsMap, setCommentsMap] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const loadPending = async () => {
    setLoading(true);
    try {
      const data = await procureApi.listRequests({ status: 'PENDING_APPROVAL' });
      setRequests(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPending();
  }, []);

  const handleDecision = async (reqId: string, decision: 'APPROVED' | 'REJECTED' | 'NEEDS_INFO') => {
    const comments = (commentsMap[reqId] || '').trim();
    if ((decision === 'REJECTED' || decision === 'NEEDS_INFO') && comments.length < 3) {
      setFeedback({
        type: 'error',
        text: 'A written reason (at least 3 characters) is required when rejecting or requesting more information.',
      });
      return;
    }

    try {
      setBusyId(reqId);
      setFeedback(null);
      const res = await procureApi.submitApproval(reqId, {
        approver_name: userName,
        approver_role: role,
        decision,
        comments: comments || 'Approved following procurement review.',
      });
      setFeedback({
        type: 'success',
        text:
          decision === 'APPROVED'
            ? `Request ${reqId} approved! Purchase Order ${res.request?.purchase_order?.po_number || ''} generated.`
            : `Request ${reqId} marked as ${decision}.`,
      });
      await loadPending();
    } catch (err: any) {
      setFeedback({
        type: 'error',
        text: err?.response?.data?.detail || 'Authorization or validation failed while recording decision.',
      });
    } finally {
      setBusyId(null);
    }
  };

  if (loading) return <LoadingSpinner label="Loading Approval Inbox..." />;

  const isAuthorized = role === 'PROCUREMENT_MANAGER' || role === 'ADMIN';

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Human Approval Inbox</h1>
          <p className="text-sm text-slate-500 mt-1">
            AI never approves requests or issues POs. Authorized human review is mandatory prior to Purchase Order generation.
          </p>
        </div>
        <div className="text-xs px-3 py-1.5 rounded-lg bg-slate-100 border border-slate-200 font-medium text-slate-700">
          Acting as: <span className="font-bold text-slate-900">{userName} ({role})</span>
        </div>
      </div>

      {!isAuthorized && (
        <div className="bg-amber-50 border border-amber-300 rounded-xl p-4 text-sm text-amber-900 flex items-center gap-3">
          <Lock className="w-5 h-5 shrink-0 text-amber-700" />
          <div>
            You are currently viewing as <span className="font-bold">REQUESTER</span>. Only{' '}
            <span className="font-bold">PROCUREMENT_MANAGER</span> or <span className="font-bold">ADMIN</span> can
            approve or reject requests (enforced on the backend). Switch roles in the top bar or Settings.
          </div>
        </div>
      )}

      {feedback && (
        <div
          className={`rounded-xl p-4 text-sm border ${
            feedback.type === 'success'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
              : 'bg-red-50 border-red-200 text-red-900'
          }`}
        >
          {feedback.text}
        </div>
      )}

      {requests.length === 0 ? (
        <EmptyState
          title="Approval Inbox is clear"
          description="There are no purchase requests currently waiting in PENDING_APPROVAL."
          action={
            <Link
              to="/requests/new"
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700"
            >
              Submit New Request
            </Link>
          }
        />
      ) : (
        <div className="space-y-5">
          {requests.map((pr) => {
            const recQuote = pr.quotes.find((q) => q.is_recommended);
            return (
              <div key={pr.id} className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <Link to={`/requests/${pr.id}`} className="text-lg font-bold text-slate-900 hover:text-blue-700">
                        {pr.title}
                      </Link>
                      <StatusBadge status={pr.status} />
                      <StatusBadge status={pr.priority} />
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      {pr.id} · Dept: {pr.department} · Requester: {pr.requester_name} · Qty: {pr.quantity}
                    </p>
                  </div>
                  <div className="text-right">
                    <div className="text-xs text-slate-500">Estimated Total Cost</div>
                    <div className="text-xl font-bold text-slate-900">{formatINR(pr.estimated_total_cost)}</div>
                    <div className="text-xs text-slate-500">Budget: {formatINR(pr.total_budget)}</div>
                  </div>
                </div>

                {/* Escalation & Policy Flags */}
                {((pr.escalation_reasons?.length || 0) > 0 || (pr.policy_violations?.length || 0) > 0 || pr.duplicate_detected) && (
                  <div className="bg-rose-50 border border-rose-200 rounded-lg p-3.5 space-y-1">
                    <div className="text-xs font-bold text-rose-900 flex items-center gap-1.5">
                      <ShieldAlert className="w-4 h-4" />
                      Escalation & Policy Review Reasons
                    </div>
                    {[...(pr.escalation_reasons || []), ...(pr.policy_violations || [])]
                      .filter((v, idx, arr) => arr.indexOf(v) === idx)
                      .map((reason, i) => (
                        <p key={i} className="text-xs text-rose-800">• {reason}</p>
                      ))}
                  </div>
                )}

                {/* Recommended Vendor & AI Summary */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="bg-slate-50 border border-slate-200 rounded-lg p-3.5">
                    <div className="text-xs font-semibold text-slate-500 uppercase mb-1">Recommended Vendor</div>
                    {recQuote ? (
                      <>
                        <div className="font-semibold text-slate-900 text-sm">
                          {recQuote.vendor_name} — {formatINR(recQuote.total_price)}
                        </div>
                        <div className="text-xs text-slate-600 mt-0.5">
                          Score: {recQuote.total_score}/100 · Delivery: {recQuote.delivery_days} days · Rating: {recQuote.vendor_rating}
                        </div>
                      </>
                    ) : (
                      <div className="text-xs text-slate-500">No vendor recommendation (flagged before quoting).</div>
                    )}
                  </div>
                  <div className="bg-blue-50 border border-blue-200 rounded-lg p-3.5">
                    <div className="text-xs font-semibold text-blue-800 uppercase mb-1">Automated Explanation</div>
                    <p className="text-xs text-blue-900 leading-relaxed">
                      {pr.ai_analysis || 'All deterministic checks completed. Review quotation trade-offs and decide.'}
                    </p>
                  </div>
                </div>

                {/* Decision Form */}
                <div className="pt-3 border-t border-slate-100 space-y-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Approver Decision Notes / Written Reason (Required for Reject or More Info)
                    </label>
                    <input
                      type="text"
                      value={commentsMap[pr.id] || ''}
                      onChange={(e) => setCommentsMap({ ...commentsMap, [pr.id]: e.target.value })}
                      placeholder="Enter justification, approval notes, or reason for rejection..."
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
                    />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <Link
                      to={`/requests/${pr.id}`}
                      className="text-xs font-semibold text-blue-600 hover:underline inline-flex items-center gap-1"
                    >
                      Inspect Full Request & Quotes <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                    <div className="flex flex-wrap gap-2">
                      <button
                        onClick={() => handleDecision(pr.id, 'NEEDS_INFO')}
                        disabled={busyId === pr.id}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-amber-100 text-amber-900 border border-amber-300 rounded-lg text-xs font-semibold hover:bg-amber-200 disabled:opacity-50"
                      >
                        <HelpCircle className="w-4 h-4" />
                        Request More Info
                      </button>
                      <button
                        onClick={() => handleDecision(pr.id, 'REJECTED')}
                        disabled={busyId === pr.id}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-rose-600 text-white rounded-lg text-xs font-semibold hover:bg-rose-700 disabled:opacity-50"
                      >
                        <XCircle className="w-4 h-4" />
                        Reject
                      </button>
                      <button
                        onClick={() => handleDecision(pr.id, 'APPROVED')}
                        disabled={busyId === pr.id}
                        className="inline-flex items-center gap-1.5 px-4 py-2 bg-emerald-600 text-white rounded-lg text-xs font-semibold hover:bg-emerald-700 disabled:opacity-50"
                      >
                        <CheckCircle2 className="w-4 h-4" />
                        {busyId === pr.id ? 'Processing...' : 'Approve & Generate PO'}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
