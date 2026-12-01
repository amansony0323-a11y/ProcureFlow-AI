import React from 'react';

const STATUS_STYLES: Record<string, string> = {
  SUBMITTED: 'bg-slate-100 text-slate-700 border-slate-200',
  EXTRACTING: 'bg-sky-50 text-sky-700 border-sky-200',
  NEEDS_INFO: 'bg-amber-50 text-amber-800 border-amber-300',
  VALIDATING: 'bg-sky-50 text-sky-700 border-sky-200',
  DUPLICATE_CHECK: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  POLICY_CHECK: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  QUOTING: 'bg-blue-50 text-blue-700 border-blue-200',
  PENDING_APPROVAL: 'bg-amber-50 text-amber-800 border-amber-300',
  APPROVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  REJECTED: 'bg-rose-50 text-rose-700 border-rose-200',
  PO_GENERATED: 'bg-emerald-100 text-emerald-800 border-emerald-300',
  FAILED: 'bg-red-50 text-red-700 border-red-300',
  ACTIVE: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  INACTIVE: 'bg-slate-100 text-slate-600 border-slate-300',
  ISSUED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  LOW: 'bg-slate-100 text-slate-600 border-slate-200',
  MEDIUM: 'bg-blue-50 text-blue-700 border-blue-200',
  HIGH: 'bg-orange-50 text-orange-700 border-orange-200',
  URGENT: 'bg-rose-50 text-rose-700 border-rose-200',
};

export const StatusBadge: React.FC<{ status: string; className?: string }> = ({ status, className = '' }) => {
  const normalized = (status || 'UNKNOWN').toUpperCase();
  const style = STATUS_STYLES[normalized] || 'bg-slate-100 text-slate-700 border-slate-200';
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${style} ${className}`}
    >
      {normalized.replace(/_/g, ' ')}
    </span>
  );
};
