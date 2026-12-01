import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';
import {
  ClipboardList,
  Clock,
  CheckCircle2,
  AlertTriangle,
  Sparkles,
  FilePlus2,
  Database,
  ShieldAlert,
  RefreshCw,
  ArrowRight,
  Timer,
} from 'lucide-react';
import { formatINR, procureApi } from '../services/api';
import { DashboardMetrics } from '../types';
import { EmptyState, LoadingSpinner } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';

const STATUS_COLORS = ['#2563eb', '#0ea5e9', '#10b981', '#f59e0b', '#ef4444', '#6366f1', '#64748b'];

export const DashboardPage: React.FC = () => {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const navigate = useNavigate();

  const loadMetrics = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await procureApi.getMetrics();
      setMetrics(data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load live dashboard metrics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMetrics();
  }, []);

  const handleSeedScenarios = async () => {
    try {
      setActionLoading(true);
      await procureApi.seedDemoData(false);
      await loadMetrics();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to seed demo scenarios.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleCreateSample = async () => {
    try {
      setActionLoading(true);
      const pr = await procureApi.runSimulation('NORMAL');
      navigate(`/requests/${pr.id}`);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to create sample request.');
    } finally {
      setActionLoading(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading live procurement metrics..." />;

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-xl p-6 text-red-800 flex items-center justify-between">
        <div>
          <h3 className="font-semibold">Unable to load dashboard</h3>
          <p className="text-sm mt-1">{error}</p>
        </div>
        <button
          onClick={loadMetrics}
          className="px-4 py-2 bg-red-600 text-white rounded-lg text-sm font-medium hover:bg-red-700"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!metrics || metrics.total_requests === 0) {
    return (
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Procurement Automation Dashboard</h1>
            <p className="text-sm text-slate-500 mt-1">
              Live operational telemetry backed by SQLite/PostgreSQL — zero hardcoded stats.
            </p>
          </div>
        </div>

        <EmptyState
          icon={<ClipboardList className="w-6 h-6" />}
          title="No purchase requests yet"
          description="Submit your first purchase request, upload a procurement document, or load the 6 hackathon demonstration scenarios (Normal, Budget Exceeded, Missing Info, Duplicate, Timeout Recovery, Suspicious Quote)."
          action={
            <div className="flex flex-wrap items-center justify-center gap-3">
              <button
                onClick={handleCreateSample}
                disabled={actionLoading}
                className="inline-flex items-center gap-2 px-4 py-2.5 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700 disabled:opacity-50"
              >
                <Sparkles className="w-4 h-4" />
                Create Sample Request
              </button>
              <button
                onClick={handleSeedScenarios}
                disabled={actionLoading}
                className="inline-flex items-center gap-2 px-4 py-2.5 bg-slate-900 text-white rounded-lg text-sm font-semibold hover:bg-slate-800 disabled:opacity-50"
              >
                <Database className="w-4 h-4" />
                Load 6 Demo Scenarios
              </button>
              <Link
                to="/requests/new"
                className="inline-flex items-center gap-2 px-4 py-2.5 bg-white border border-slate-300 text-slate-700 rounded-lg text-sm font-semibold hover:bg-slate-50"
              >
                <FilePlus2 className="w-4 h-4" />
                Manual Request Form
              </Link>
            </div>
          }
        />
      </div>
    );
  }

  const kpiCards = [
    {
      label: 'Total Purchase Requests',
      value: metrics.total_requests,
      sub: `${metrics.average_processing_time_seconds}s avg workflow duration`,
      icon: ClipboardList,
      tone: 'text-blue-600 bg-blue-50',
    },
    {
      label: 'Requests Being Processed',
      value: metrics.processing_requests,
      sub: `${metrics.vendor_failures_recovered} vendor failure(s) recovered`,
      icon: RefreshCw,
      tone: 'text-sky-600 bg-sky-50',
    },
    {
      label: 'Pending Approvals',
      value: metrics.pending_approvals,
      sub: `${metrics.human_approvals_count} human decision(s) recorded`,
      icon: Clock,
      tone: 'text-amber-600 bg-amber-50',
    },
    {
      label: 'Completed Purchase Orders',
      value: metrics.completed_pos,
      sub: `${metrics.automation_success_rate}% workflow completion rate`,
      icon: CheckCircle2,
      tone: 'text-emerald-600 bg-emerald-50',
    },
    {
      label: 'Exceptions Detected',
      value: metrics.exceptions_detected,
      sub: `${metrics.duplicates_prevented} duplicate(s) prevented`,
      icon: AlertTriangle,
      tone: 'text-rose-600 bg-rose-50',
    },
    {
      label: 'Est. Processing Time Saved',
      value: `${metrics.estimated_time_saved_hours} hrs`,
      sub: `Est. vs ${metrics.manual_baseline_hours_per_request}h/req manual baseline`,
      icon: Timer,
      tone: 'text-indigo-600 bg-indigo-50',
    },
  ];

  const successGaugeData = [
    { name: 'Automated Success', value: metrics.automation_success_rate },
    { name: 'Exceptions / Halted', value: Math.max(0, Number((100 - metrics.automation_success_rate).toFixed(1))) },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Procurement Automation Dashboard</h1>
          <p className="text-sm text-slate-500 mt-1">
            Live metrics computed from stored database records. Estimated time savings use the configurable{' '}
            {metrics.manual_baseline_hours_per_request}h manual baseline.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={loadMetrics}
            className="inline-flex items-center gap-2 px-3.5 py-2 bg-white border border-slate-300 text-slate-700 rounded-lg text-sm font-medium hover:bg-slate-50"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
          <Link
            to="/requests/new"
            className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700 shadow-sm"
          >
            <FilePlus2 className="w-4 h-4" />
            New Purchase Request
          </Link>
        </div>
      </div>

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm flex items-start justify-between gap-4"
            >
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{card.label}</p>
                <p className="text-2xl font-bold text-slate-900 mt-1.5">{card.value}</p>
                <p className="text-xs text-slate-500 mt-1.5">{card.sub}</p>
              </div>
              <div className={`w-10 h-10 rounded-lg flex items-center justify-center shrink-0 ${card.tone}`}>
                <Icon className="w-5 h-5" />
              </div>
            </div>
          );
        })}
      </div>

      {/* Measurement Strip */}
      <div className="bg-slate-900 text-white rounded-xl p-4 grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div>
          <div className="text-xs text-slate-400">Duplicates Prevented</div>
          <div className="text-lg font-bold mt-0.5">{metrics.duplicates_prevented}</div>
        </div>
        <div>
          <div className="text-xs text-slate-400">Vendor Failures Recovered</div>
          <div className="text-lg font-bold mt-0.5">{metrics.vendor_failures_recovered}</div>
        </div>
        <div>
          <div className="text-xs text-slate-400">Human Approvals Logged</div>
          <div className="text-lg font-bold mt-0.5">{metrics.human_approvals_count}</div>
        </div>
        <div>
          <div className="text-xs text-slate-400">Manual Interventions</div>
          <div className="text-lg font-bold mt-0.5">{metrics.manual_interventions_count}</div>
        </div>
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Requests by Status */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Purchase Requests by Status</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metrics.status_distribution} margin={{ top: 5, right: 10, left: -15, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="status" tick={{ fontSize: 10 }} angle={-20} textAnchor="end" height={50} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Requests" radius={[6, 6, 0, 0]}>
                  {metrics.status_distribution.map((_, index) => (
                    <Cell key={index} fill={STATUS_COLORS[index % STATUS_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Monthly Procurement Spending */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Monthly Procurement Spending (INR)</h2>
          <div className="h-64">
            {metrics.monthly_spending.length === 0 ? (
              <div className="h-full flex items-center justify-center text-sm text-slate-400">
                No committed or pipeline spending recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={metrics.monthly_spending} margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val: any) => formatINR(val)} />
                  <Legend />
                  <Bar dataKey="committed_spend" name="Committed PO Spend" fill="#1e40af" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="pipeline_spend" name="Approval Pipeline" fill="#60a5fa" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Vendor Quotation Comparison */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Vendor Quotation Comparison (Avg Composite Score)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metrics.vendor_comparison_summary} margin={{ top: 5, right: 10, left: -10, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="vendor_name" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="avg_score" name="Avg Score (/100)" fill="#2563eb" radius={[6, 6, 0, 0]} />
                <Bar dataKey="recommended_count" name="Times Recommended" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Automation Success Rate */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-2">
            <h2 className="text-sm font-semibold text-slate-900">Automation Workflow Success Rate</h2>
            <span className="text-lg font-bold text-blue-700">{metrics.automation_success_rate}%</span>
          </div>
          <p className="text-xs text-slate-500 mb-2">
            Share of requests reaching Approval / PO generation without stalling in NEEDS_INFO or FAILED.
          </p>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={successGaugeData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={80}
                  paddingAngle={4}
                >
                  <Cell fill="#10b981" />
                  <Cell fill="#f59e0b" />
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Activity Sections */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Newly Submitted */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Newly Submitted Requests</h2>
            <Link to="/requests" className="text-xs font-medium text-blue-600 hover:underline inline-flex items-center gap-1">
              View all <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          <div className="divide-y divide-slate-100">
            {metrics.recent_activity.newly_submitted.map((item) => (
              <Link
                key={item.id}
                to={`/requests/${item.id}`}
                className="py-3 flex items-center justify-between gap-3 hover:bg-slate-50 px-2 rounded-lg transition-colors"
              >
                <div className="min-w-0">
                  <div className="text-sm font-medium text-slate-900 truncate">{item.title}</div>
                  <div className="text-xs text-slate-500">
                    {item.id} · {item.department || 'Unspecified'} · {formatINR(item.estimated_total_cost)}
                  </div>
                </div>
                <StatusBadge status={item.status} />
              </Link>
            ))}
          </div>
        </div>

        {/* Awaiting Approval */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Requests Awaiting Approval</h2>
            <Link to="/approvals" className="text-xs font-medium text-blue-600 hover:underline inline-flex items-center gap-1">
              Open Inbox <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {metrics.recent_activity.awaiting_approval.length === 0 ? (
            <p className="text-sm text-slate-400 py-6 text-center">No requests currently awaiting approval.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {metrics.recent_activity.awaiting_approval.map((item) => (
                <Link
                  key={item.id}
                  to={`/requests/${item.id}`}
                  className="py-3 flex items-center justify-between gap-3 hover:bg-slate-50 px-2 rounded-lg transition-colors"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-slate-900 truncate">{item.title}</div>
                    <div className="text-xs text-slate-500">
                      {item.id} · {item.requester_name} · {formatINR(item.estimated_total_cost)}
                    </div>
                  </div>
                  {item.escalation_count > 0 ? (
                    <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
                      {item.escalation_count} Escalation(s)
                    </span>
                  ) : (
                    <StatusBadge status="PENDING_APPROVAL" />
                  )}
                </Link>
              ))}
            </div>
          )}
        </div>

        {/* Recently Completed POs */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Recently Completed Purchase Orders</h2>
            <Link to="/purchase-orders" className="text-xs font-medium text-blue-600 hover:underline inline-flex items-center gap-1">
              All POs <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {metrics.recent_activity.completed_pos.length === 0 ? (
            <p className="text-sm text-slate-400 py-6 text-center">No purchase orders generated yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {metrics.recent_activity.completed_pos.map((po) => (
                <Link
                  key={po.po_number}
                  to={`/requests/${po.request_id}`}
                  className="py-3 flex items-center justify-between gap-3 hover:bg-slate-50 px-2 rounded-lg transition-colors"
                >
                  <div>
                    <div className="text-sm font-medium text-slate-900">{po.po_number}</div>
                    <div className="text-xs text-slate-500">
                      {po.vendor_name} · Req {po.request_id}
                    </div>
                  </div>
                  <div className="text-sm font-semibold text-emerald-700">{formatINR(po.total_amount)}</div>
                </Link>
              ))}
            </div>
          )}
        </div>

        {/* Recent Exceptions */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-rose-600" />
              Recent Exceptions & Policy Flags
            </h2>
          </div>
          {metrics.recent_activity.recent_exceptions.length === 0 ? (
            <p className="text-sm text-slate-400 py-6 text-center">No exceptions detected.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {metrics.recent_activity.recent_exceptions.map((exc) => (
                <Link
                  key={exc.id}
                  to={`/requests/${exc.id}`}
                  className="py-3 block hover:bg-slate-50 px-2 rounded-lg transition-colors"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-slate-900 truncate">{exc.title}</span>
                    <StatusBadge status={exc.status} />
                  </div>
                  <p className="text-xs text-rose-700 mt-1 line-clamp-2">
                    {exc.reasons?.[0] || 'Flagged for human inspection.'}
                  </p>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
