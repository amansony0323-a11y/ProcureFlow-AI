import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Play, Save, Database, Zap, Power } from 'lucide-react';
import { procureApi } from '../services/api';
import { DEMO_PROFILES, useDemoRole } from '../context/DemoContext';
import { DemoRole, PolicySettings, Vendor } from '../types';
import { LoadingSpinner } from '../components/EmptyState';
import { StatusBadge } from '../components/StatusBadge';

const SCENARIOS = [
  { id: 'NORMAL', label: 'Scenario A: Normal Request', desc: 'Clean flow through validation, quoting & approval.' },
  { id: 'BUDGET_EXCEEDED', label: 'Scenario B: Budget Exceeded', desc: 'Policy engine detects cap breach & escalates.' },
  { id: 'MISSING_INFO', label: 'Scenario C: Missing Info', desc: 'Missing financial fields route to NEEDS_INFO.' },
  { id: 'DUPLICATE', label: 'Scenario D: Duplicate Request', desc: 'Duplicate detector blocks duplicate PO flow.' },
  { id: 'TIMEOUT', label: 'Scenario E: Vendor API Timeout & Recovery', desc: 'Simulates timeout, bounded retry, and recovery.' },
  { id: 'INCOMPLETE_QUOTE', label: 'Incomplete Vendor Quote', desc: 'Rejects malformed vendor payload safely.' },
  { id: 'INACTIVE_VENDOR', label: 'Inactive Vendor Exclusion', desc: 'Excludes inactive vendor from recommendation.' },
  { id: 'SUSPICIOUS_QUOTE', label: 'Scenario F: Suspicious Quote', desc: 'Flags anomalous pricing for human review.' },
];

export const SettingsPage: React.FC = () => {
  const navigate = useNavigate();
  const { role, setRole } = useDemoRole();
  const [settings, setSettings] = useState<PolicySettings | null>(null);
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const [cfg, vList] = await Promise.all([procureApi.getSettings(), procureApi.listVendors()]);
      setSettings(cfg);
      setVendors(vList);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    try {
      setBusy(true);
      const updated = await procureApi.updateSettings(settings);
      setSettings(updated);
      setMessage('Policy thresholds & benchmark settings saved.');
    } finally {
      setBusy(false);
    }
  };

  const handleTriggerScenario = async (scenarioId: string) => {
    try {
      setBusy(true);
      const pr = await procureApi.runSimulation(scenarioId);
      navigate(`/requests/${pr.id}`);
    } finally {
      setBusy(false);
    }
  };

  const handleSeedAll = async () => {
    try {
      setBusy(true);
      const res = await procureApi.seedDemoData(true);
      setMessage(res.message || 'Seeded all 6 hackathon scenarios.');
    } finally {
      setBusy(false);
    }
  };

  const handleToggleVendor = async (v: Vendor) => {
    const next = v.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE';
    const updated = await procureApi.updateVendorStatus(v.id, next);
    setVendors((prev) => prev.map((item) => (item.id === v.id ? updated : item)));
  };

  if (loading || !settings) return <LoadingSpinner label="Loading settings & demo controls..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Settings & Demo Controls</h1>
        <p className="text-sm text-slate-500 mt-1">
          Switch demo roles, trigger controlled failure scenarios, toggle vendor status, and configure deterministic policy thresholds.
        </p>
      </div>

      {message && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl px-4 py-3 text-sm font-medium">
          {message}
        </div>
      )}

      {/* Role Switcher */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Simulated User Role</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {(Object.keys(DEMO_PROFILES) as DemoRole[]).map((r) => {
            const p = DEMO_PROFILES[r];
            const active = role === r;
            return (
              <button
                key={r}
                type="button"
                onClick={() => setRole(r)}
                className={`p-3.5 rounded-xl border text-left transition-colors ${
                  active ? 'border-blue-600 bg-blue-50' : 'border-slate-200 hover:bg-slate-50'
                }`}
              >
                <div className="text-xs font-bold uppercase text-blue-700">{p.role}</div>
                <div className="text-sm font-semibold text-slate-900 mt-0.5">{p.name}</div>
                <div className="text-xs text-slate-500 mt-0.5">{p.label}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Hackathon Failure & Scenario Simulator */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Zap className="w-4 h-4 text-amber-600" />
              Controlled Failure & Hackathon Scenario Simulator
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Launch any end-to-end scenario immediately and inspect its workflow, quotes, exceptions, and audit logs.
            </p>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={handleSeedAll}
            className="inline-flex items-center gap-2 px-4 py-2 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
          >
            <Database className="w-4 h-4" />
            Seed All 6 Demo Scenarios
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {SCENARIOS.map((sc) => (
            <button
              key={sc.id}
              type="button"
              disabled={busy}
              onClick={() => handleTriggerScenario(sc.id)}
              className="p-3.5 rounded-xl border border-slate-200 hover:border-blue-400 hover:bg-blue-50/40 text-left flex flex-col justify-between gap-2 transition-colors disabled:opacity-50"
            >
              <div>
                <div className="text-xs font-bold text-slate-900">{sc.label}</div>
                <p className="text-xs text-slate-500 mt-1">{sc.desc}</p>
              </div>
              <span className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600">
                <Play className="w-3 h-3" /> Run Scenario
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Simulated Vendor Controls */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
        <h2 className="text-sm font-semibold text-slate-900">Simulated Vendor Status Controls</h2>
        <div className="divide-y divide-slate-100">
          {vendors.map((v) => (
            <div key={v.id} className="py-3 flex items-center justify-between gap-4">
              <div>
                <div className="font-semibold text-sm text-slate-900">{v.name}</div>
                <div className="text-xs text-slate-500">
                  Std Price: INR {v.standard_unit_price} · Delivery: {v.standard_delivery_days} days · Rating: {v.rating}
                </div>
              </div>
              <div className="flex items-center gap-3">
                <StatusBadge status={v.status} />
                <button
                  type="button"
                  onClick={() => handleToggleVendor(v)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Power className="w-3.5 h-3.5" />
                  Set {v.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE'}
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Deterministic Policy Configuration */}
      <form onSubmit={handleSaveSettings} className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
        <h2 className="text-sm font-semibold text-slate-900">Deterministic Policy Thresholds & Baseline</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Manager Approval Threshold (INR)</label>
            <input
              type="number"
              value={settings.approval_threshold_manager}
              onChange={(e) => setSettings({ ...settings, approval_threshold_manager: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Admin Escalation Threshold (INR)</label>
            <input
              type="number"
              value={settings.approval_threshold_admin}
              onChange={(e) => setSettings({ ...settings, approval_threshold_admin: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Manual Baseline (Hours / Request)</label>
            <input
              type="number"
              step="0.5"
              value={settings.manual_processing_time_hours}
              onChange={(e) => setSettings({ ...settings, manual_processing_time_hours: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Duplicate Handling Mode</label>
            <select
              value={settings.duplicate_action}
              onChange={(e) => setSettings({ ...settings, duplicate_action: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="FLAG">FLAG (Escalate for Review)</option>
              <option value="BLOCK">BLOCK (Halt Quoting & Escalate)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Max Vendor API Retries</label>
            <input
              type="number"
              min="1"
              max="5"
              value={settings.max_vendor_retries}
              onChange={(e) => setSettings({ ...settings, max_vendor_retries: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={busy}
            className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700 disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            Save Policy Settings
          </button>
        </div>
      </form>
    </div>
  );
};
