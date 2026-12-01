import React from 'react';
import { CheckCircle2, Circle, AlertTriangle, XCircle, Clock } from 'lucide-react';
import { WorkflowStatus } from '../types';

const PIPELINE_STEPS = [
  { key: 'SUBMITTED', label: 'Submitted' },
  { key: 'VALIDATING', label: 'Field Validation' },
  { key: 'DUPLICATE_CHECK', label: 'Duplicate Check' },
  { key: 'POLICY_CHECK', label: 'Policy & Budget' },
  { key: 'QUOTING', label: 'Vendor Quotes' },
  { key: 'PENDING_APPROVAL', label: 'Human Approval' },
  { key: 'APPROVED', label: 'Approved' },
  { key: 'PO_GENERATED', label: 'PO Generated' },
];

const ORDER_MAP: Record<string, number> = {
  SUBMITTED: 0,
  EXTRACTING: 0,
  NEEDS_INFO: 1,
  VALIDATING: 1,
  DUPLICATE_CHECK: 2,
  POLICY_CHECK: 3,
  QUOTING: 4,
  FAILED: 4,
  PENDING_APPROVAL: 5,
  APPROVED: 6,
  REJECTED: 5,
  PO_GENERATED: 7,
};

export const WorkflowTimeline: React.FC<{ status: WorkflowStatus }> = ({ status }) => {
  const currentIdx = ORDER_MAP[status] ?? 0;

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-slate-900">Procurement Workflow Pipeline</h3>
        <span className="text-xs text-slate-500">State: {status}</span>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
        {PIPELINE_STEPS.map((step, idx) => {
          const isCompleted =
            status === 'PO_GENERATED'
              ? true
              : idx < currentIdx || (status === 'APPROVED' && idx <= 6);
          const isCurrent = idx === currentIdx && status !== 'PO_GENERATED';
          const isError = isCurrent && (status === 'FAILED' || status === 'REJECTED');
          const isWarning = isCurrent && (status === 'NEEDS_INFO' || status === 'PENDING_APPROVAL');

          let boxClass = 'border-slate-200 bg-slate-50 text-slate-500';
          let Icon = Circle;

          if (isCompleted) {
            boxClass = 'border-emerald-200 bg-emerald-50 text-emerald-800';
            Icon = CheckCircle2;
          } else if (isError) {
            boxClass = 'border-red-300 bg-red-50 text-red-800';
            Icon = XCircle;
          } else if (isWarning) {
            boxClass = 'border-amber-300 bg-amber-50 text-amber-800';
            Icon = status === 'NEEDS_INFO' ? AlertTriangle : Clock;
          } else if (isCurrent) {
            boxClass = 'border-blue-300 bg-blue-50 text-blue-800';
            Icon = Clock;
          }

          return (
            <div key={step.key} className={`rounded-lg border p-2.5 flex flex-col gap-1.5 ${boxClass}`}>
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wide opacity-75">
                  Step {idx + 1}
                </span>
                <Icon className="w-4 h-4 shrink-0" />
              </div>
              <div className="text-xs font-semibold leading-tight">{step.label}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
