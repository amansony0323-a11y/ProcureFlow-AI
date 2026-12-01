import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Upload, Sparkles, AlertCircle, CheckCircle2, FileText, Play } from 'lucide-react';
import { procureApi } from '../services/api';
import { useDemoRole } from '../context/DemoContext';

const DEPARTMENTS = [
  'Engineering',
  'IT',
  'Operations',
  'Marketing',
  'Human Resources',
  'Sales',
  'Facilities',
  'General',
];

export const NewRequestPage: React.FC = () => {
  const navigate = useNavigate();
  const { userName } = useDemoRole();

  const [form, setForm] = useState({
    title: '',
    item_name: '',
    description: '',
    quantity: '',
    department: 'Engineering',
    estimated_unit_price: '',
    total_budget: '',
    required_delivery_date: '',
    business_justification: '',
    requester_name: userName,
    priority: 'MEDIUM',
    simulation_type: '',
  });

  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [extracting, setExtracting] = useState(false);
  const [extractionMeta, setExtractionMeta] = useState<{
    source: string;
    missing: string[];
    summary?: string;
    fileName: string;
  } | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadedFile(file);
    setError(null);
    setExtracting(true);
    try {
      const res = await procureApi.extractDocumentPreview(file);
      const f = res.extracted_fields || {};
      setForm((prev) => ({
        ...prev,
        title: f.title || prev.title || `Purchase Request (${file.name})`,
        item_name: f.item_name ?? '',
        description: f.description ?? '',
        quantity: f.quantity ? String(f.quantity) : '',
        department: f.department || prev.department || '',
        estimated_unit_price: f.estimated_unit_price ? String(f.estimated_unit_price) : '',
        total_budget: f.total_budget ? String(f.total_budget) : '',
        required_delivery_date: f.required_delivery_date || '',
        business_justification: f.business_justification || '',
        requester_name: f.requester_name || prev.requester_name,
        priority: f.priority || 'MEDIUM',
      }));
      setExtractionMeta({
        source: res.extraction_source,
        missing: res.missing_fields || [],
        summary: f.ai_summary,
        fileName: res.file_name,
      });
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to extract document.');
      setUploadedFile(null);
    } finally {
      setExtracting(false);
    }
  };

  const handleSubmit = async (allowIncomplete: boolean) => {
    setError(null);
    try {
      setSubmitting(true);
      const payload: Record<string, any> = {
        title: form.title.trim() || 'Untitled Purchase Request',
        item_name: form.item_name.trim() || null,
        description: form.description.trim() || null,
        quantity: form.quantity ? Number(form.quantity) : null,
        department: form.department.trim() || null,
        estimated_unit_price: form.estimated_unit_price ? Number(form.estimated_unit_price) : null,
        total_budget: form.total_budget ? Number(form.total_budget) : null,
        required_delivery_date: form.required_delivery_date || null,
        business_justification: form.business_justification.trim() || null,
        requester_name: form.requester_name.trim() || null,
        priority: form.priority,
        simulation_type: form.simulation_type || null,
        allow_incomplete: allowIncomplete,
      };

      // Create first without auto_process if file attached so document upload audit precedes workflow
      const created = await procureApi.createRequest(payload, !uploadedFile);
      if (uploadedFile) {
        await procureApi.uploadRequestDocument(created.id, uploadedFile);
        await procureApi.processRequest(created.id);
      }
      navigate(`/requests/${created.id}`);
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setError(
        typeof detail === 'string'
          ? detail
          : Array.isArray(detail)
          ? detail.map((d: any) => d.msg).join(', ')
          : 'Failed to submit purchase request.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const loadPresetNormal = () => {
    setForm({
      title: 'Engineering Developer Laptops Q4',
      item_name: 'Enterprise Developer Laptop 16-inch',
      description: '32GB RAM, 1TB SSD developer workstations with 3-year warranty',
      quantity: '5',
      department: 'Engineering',
      estimated_unit_price: '68000',
      total_budget: '400000',
      required_delivery_date: '2026-12-20',
      business_justification: 'Onboarding 5 backend engineers for the automation platform team.',
      requester_name: userName,
      priority: 'HIGH',
      simulation_type: '',
    });
    setExtractionMeta(null);
    setUploadedFile(null);
    setError(null);
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">New Purchase Request</h1>
          <p className="text-sm text-slate-500 mt-1">
            Submit manually or upload a PDF, TXT, or DOCX request memo for structured AI extraction and review.
          </p>
        </div>
        <button
          type="button"
          onClick={loadPresetNormal}
          className="px-3.5 py-2 bg-white border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          Fill Sample Data
        </button>
      </div>

      {/* Document Upload Card */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-blue-600" />
              Document Upload & Structured Extraction
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Supports PDF, TXT, and DOCX (max 10 MB). Missing financial fields are never invented and will route to{' '}
              <span className="font-semibold">NEEDS_INFO</span>.
            </p>
          </div>
          <label className="inline-flex items-center gap-2 px-4 py-2 bg-blue-50 text-blue-700 border border-blue-200 rounded-lg text-sm font-semibold cursor-pointer hover:bg-blue-100">
            <Upload className="w-4 h-4" />
            <span>{extracting ? 'Extracting...' : 'Upload Document'}</span>
            <input
              type="file"
              accept=".pdf,.txt,.docx"
              onChange={handleFileChange}
              className="hidden"
              disabled={extracting}
            />
          </label>
        </div>

        {extractionMeta && (
          <div className="mt-4 p-4 rounded-lg border border-slate-200 bg-slate-50 space-y-2">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
                <FileText className="w-4 h-4 text-blue-600" />
                <span>{extractionMeta.fileName}</span>
              </div>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-100 text-blue-800">
                Source: {extractionMeta.source}
              </span>
            </div>
            {extractionMeta.summary && <p className="text-xs text-slate-600">{extractionMeta.summary}</p>}
            {extractionMeta.missing.length > 0 ? (
              <div className="flex items-start gap-2 text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-md p-2.5">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <div>
                  <span className="font-semibold">Missing fields detected:</span> {extractionMeta.missing.join(', ')}.
                  Complete them below or submit as-is to test the <span className="font-semibold">NEEDS_INFO</span> workflow gate.
                </div>
              </div>
            ) : (
              <div className="flex items-center gap-2 text-xs text-emerald-700">
                <CheckCircle2 className="w-4 h-4" />
                <span>All mandatory fields extracted cleanly. Review values below before processing.</span>
              </div>
            )}
          </div>
        )}
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Purchase Request Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSubmit(false);
        }}
        className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-5"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Request Title *</label>
            <input
              type="text"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="e.g., Engineering Developer Laptops Q4"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Item / Product Name *</label>
            <input
              type="text"
              value={form.item_name}
              onChange={(e) => setForm({ ...form, item_name: e.target.value })}
              placeholder="e.g., Enterprise Laptop 16-inch"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Department *</label>
            <select
              value={form.department}
              onChange={(e) => setForm({ ...form, department: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white focus:ring-2 focus:ring-blue-500 outline-none"
            >
              <option value="">Select department...</option>
              {DEPARTMENTS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Quantity *</label>
            <input
              type="number"
              min="1"
              value={form.quantity}
              onChange={(e) => setForm({ ...form, quantity: e.target.value })}
              placeholder="e.g., 5"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Estimated Unit Price (INR) *</label>
            <input
              type="number"
              step="0.01"
              min="0.01"
              value={form.estimated_unit_price}
              onChange={(e) => setForm({ ...form, estimated_unit_price: e.target.value })}
              placeholder="e.g., 68000"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Total Budget (INR) *</label>
            <input
              type="number"
              step="0.01"
              min="0.01"
              value={form.total_budget}
              onChange={(e) => setForm({ ...form, total_budget: e.target.value })}
              placeholder="e.g., 400000"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Required Delivery Date</label>
            <input
              type="date"
              value={form.required_delivery_date}
              onChange={(e) => setForm({ ...form, required_delivery_date: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Requester Name *</label>
            <input
              type="text"
              value={form.requester_name}
              onChange={(e) => setForm({ ...form, requester_name: e.target.value })}
              placeholder="Full name"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Priority</label>
            <select
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white focus:ring-2 focus:ring-blue-500 outline-none"
            >
              <option value="LOW">LOW</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="HIGH">HIGH</option>
              <option value="URGENT">URGENT</option>
            </select>
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Description / Specifications</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Technical specifications or item details..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Business Justification</label>
            <textarea
              rows={2}
              value={form.business_justification}
              onChange={(e) => setForm({ ...form, business_justification: e.target.value })}
              placeholder="Explain why this purchase is required..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Optional Failure / Edge-Case Simulation Mode
            </label>
            <select
              value={form.simulation_type}
              onChange={(e) => setForm({ ...form, simulation_type: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white focus:ring-2 focus:ring-blue-500 outline-none"
            >
              <option value="">None (Standard Processing)</option>
              <option value="TIMEOUT">Vendor API Timeout (Bounded Retry + Recovery)</option>
              <option value="TIMEOUT_FAIL">Vendor API Persistent Timeout (Moves to FAILED)</option>
              <option value="INCOMPLETE_QUOTE">Vendor Incomplete Quotation Data</option>
              <option value="INACTIVE_VENDOR">Inactive Vendor Exclusion</option>
              <option value="SUSPICIOUS_QUOTE">Suspicious Quotation Anomaly</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-3 pt-4 border-t border-slate-100">
          {extractionMeta && extractionMeta.missing.length > 0 && (
            <button
              type="button"
              disabled={submitting}
              onClick={() => handleSubmit(true)}
              className="px-4 py-2.5 bg-amber-100 text-amber-900 border border-amber-300 rounded-lg text-sm font-semibold hover:bg-amber-200 disabled:opacity-50"
            >
              Submit Incomplete (Route to NEEDS_INFO)
            </button>
          )}
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700 disabled:opacity-50 shadow-sm"
          >
            <Play className="w-4 h-4" />
            {submitting ? 'Processing Workflow...' : 'Submit & Run Workflow'}
          </button>
        </div>
      </form>
    </div>
  );
};
