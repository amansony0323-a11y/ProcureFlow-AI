import axios from 'axios';
import {
  AuditLog,
  DashboardMetrics,
  DemoRole,
  PolicySettings,
  PurchaseOrder,
  PurchaseRequest,
  Vendor,
  VendorQuote,
} from '../types';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1';

export const api = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
});

export function formatINR(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—';
  const num = Number(value);
  if (Number.isNaN(num)) return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(num);
}

export function getPoPdfUrl(poId: number): string {
  const base = import.meta.env.VITE_API_BASE_URL || '/api/v1';
  return `${base}/purchase-orders/${poId}/pdf`;
}

export const procureApi = {
  health: async () => (await api.get('/health')).data,

  getMetrics: async (): Promise<DashboardMetrics> =>
    (await api.get('/dashboard/metrics')).data,

  listRequests: async (params?: { status?: string; department?: string; search?: string }): Promise<PurchaseRequest[]> =>
    (await api.get('/requests', { params })).data,

  getRequest: async (id: string): Promise<PurchaseRequest> =>
    (await api.get(`/requests/${id}`)).data,

  createRequest: async (payload: Record<string, any>, autoProcess = true): Promise<PurchaseRequest> =>
    (await api.post(`/requests?auto_process=${autoProcess}`, payload)).data,

  updateRequest: async (id: string, payload: Record<string, any>): Promise<PurchaseRequest> =>
    (await api.patch(`/requests/${id}`, payload)).data,

  processRequest: async (id: string): Promise<PurchaseRequest> =>
    (await api.post(`/requests/${id}/process`)).data,

  retryRequest: async (id: string): Promise<PurchaseRequest> =>
    (await api.post(`/requests/${id}/retry`)).data,

  extractDocumentPreview: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    return (
      await api.post('/documents/extract', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    ).data;
  },

  uploadRequestDocument: async (id: string, file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    return (
      await api.post(`/requests/${id}/documents`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
    ).data;
  },

  getQuotes: async (id: string): Promise<VendorQuote[]> =>
    (await api.get(`/requests/${id}/quotes`)).data,

  refreshQuotes: async (id: string): Promise<VendorQuote[]> =>
    (await api.post(`/requests/${id}/quotes/refresh`)).data,

  submitApproval: async (
    id: string,
    payload: { approver_name: string; approver_role: DemoRole; decision: string; comments: string }
  ) =>
    (
      await api.post(`/requests/${id}/approval`, payload, {
        headers: { 'X-Demo-Role': payload.approver_role },
      })
    ).data,

  getRequestAudit: async (id: string): Promise<AuditLog[]> =>
    (await api.get(`/requests/${id}/audit`)).data,

  listAuditLogs: async (params?: { event_type?: string; request_id?: string; search?: string }): Promise<AuditLog[]> =>
    (await api.get('/audit', { params })).data,

  listPurchaseOrders: async (): Promise<PurchaseOrder[]> =>
    (await api.get('/purchase-orders')).data,

  listVendors: async (): Promise<Vendor[]> =>
    (await api.get('/vendors')).data,

  updateVendorStatus: async (vendorId: number, status: 'ACTIVE' | 'INACTIVE'): Promise<Vendor> =>
    (await api.patch(`/vendors/${vendorId}`, { status })).data,

  getSettings: async (): Promise<PolicySettings> =>
    (await api.get('/settings')).data,

  updateSettings: async (payload: PolicySettings): Promise<PolicySettings> =>
    (await api.put('/settings', payload)).data,

  runSimulation: async (scenario: string): Promise<PurchaseRequest> =>
    (await api.post('/demo/simulate', { scenario })).data,

  seedDemoData: async (force = false) =>
    (await api.post(`/demo/seed?force=${force}`)).data,
};
