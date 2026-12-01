import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, ShieldCheck } from 'lucide-react';
import { procureApi } from '../services/api';
import { AuditLog } from '../types';
import { EmptyState, LoadingSpinner } from '../components/EmptyState';

const EVENT_TYPES = [
  'ALL',
  'REQUEST_SUBMITTED',
  'DOCUMENT_UPLOADED',
  'AI_EXTRACTION_COMPLETED',
  'VALIDATION_COMPLETED',
  'VALIDATION_FAILED',
  'DUPLICATE_CHECK_COMPLETED',
  'POLICY_CHECK_COMPLETED',
  'VENDOR_QUOTATION_REQUESTED',
  'VENDOR_QUOTATION_RECEIVED',
  'VENDOR_FAILURE',
  'RETRY_ATTEMPTED',
  'SUSPICIOUS_QUOTATION_FLAGGED',
  'APPROVAL_REQUESTED',
  'APPROVAL_DECISION',
  'PURCHASE_ORDER_GENERATED',
  'WORKFLOW_FAILURE',
];

export const AuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [eventType, setEventType] = useState('ALL');
  const [search, setSearch] = useState('');

  const loadLogs = async () => {
    setLoading(true);
    try {
      const data = await procureApi.listAuditLogs({
        event_type: eventType !== 'ALL' ? eventType : undefined,
        search: search || undefined,
      });
      setLogs(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLogs();
  }, [eventType]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Immutable Audit Logs</h1>
          <p className="text-sm text-slate-500 mt-1">
            Append-only compliance ledger recording every request, policy check, retry, approval, and PO event.
          </p>
        </div>
        <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-3 py-1.5 rounded-lg">
          <ShieldCheck className="w-4 h-4" />
          Append-Only (Edit / Delete Disabled)
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && loadLogs()}
            placeholder="Search by Request ID, actor, or description..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500 outline-none"
          />
        </div>
        <select
          value={eventType}
          onChange={(e) => setEventType(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          {EVENT_TYPES.map((ev) => (
            <option key={ev} value={ev}>
              {ev}
            </option>
          ))}
        </select>
        <button
          onClick={loadLogs}
          className="px-4 py-2 bg-slate-900 text-white rounded-lg text-sm font-medium hover:bg-slate-800"
        >
          Filter
        </button>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading audit trail..." />
      ) : logs.length === 0 ? (
        <EmptyState
          title="No audit events found"
          description="Submit or simulate a procurement request to generate immutable audit trail entries."
        />
      ) : (
        <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs sm:text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3 px-4">ID</th>
                <th className="py-3 px-4">Timestamp</th>
                <th className="py-3 px-4">Request</th>
                <th className="py-3 px-4">Event Type</th>
                <th className="py-3 px-4">Actor / Component</th>
                <th className="py-3 px-4">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((log) => (
                <tr key={log.id} className="hover:bg-slate-50">
                  <td className="py-3 px-4 font-mono text-xs text-slate-500">#{log.id}</td>
                  <td className="py-3 px-4 text-xs text-slate-500 whitespace-nowrap">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                  <td className="py-3 px-4 font-mono text-xs">
                    {log.request_id ? (
                      <Link to={`/requests/${log.request_id}`} className="text-blue-700 hover:underline">
                        {log.request_id}
                      </Link>
                    ) : (
                      '—'
                    )}
                  </td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-800 font-mono text-[11px] font-semibold">
                      {log.event_type}
                    </span>
                  </td>
                  <td className="py-3 px-4 font-medium text-slate-800">{log.actor}</td>
                  <td className="py-3 px-4 text-slate-600">{log.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
