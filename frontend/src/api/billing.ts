/** P3 多档位 / 订阅 / 订单 / 发票接口层 */
import { getAuthToken } from './auth';

export interface Plan {
  id: string;
  name: string;
  priceCny: number;
  period: '24h' | 'month';
  uses: number;
  model: string;
  search: boolean;
  features: string[];
}

export interface Subscription {
  active: boolean;
  planId: string;
  startedAt?: number;
  expiresAt?: number;
  autoRenew?: boolean;
  quota?: Record<string, unknown>;
  loginRequired?: boolean;
}

export interface Order {
  orderNo: string;
  planId: string;
  amountCny: number;
  status: 'pending' | 'paid' | 'cancelled' | 'refunded';
  createdAt: number;
  paidAt?: number;
  checkoutUrl?: string;
  providerOrderId?: string;
  paymentProvider?: string;
}

export interface PaymentConfig {
  provider: 'mock' | 'paddle';
}

export interface Invoice {
  invoiceNo: string;
  orderNo: string;
  title: string;
  amountCny: number;
  status: string;
  createdAt: number;
  issuedAt?: number;
}

export interface AdminDashboard {
  days: number;
  orders: { paid: number; revenueCny: number; pending: number };
  activeUsers: number;
  subscriptions: Array<{ plan_id: string; n: number }>;
  usage: Record<string, unknown>;
  trend: Array<{ day: string; calls: number; cost_usd: number }>;
  invoices: Record<string, number>;
}

function headers(): Record<string, string> {
  const token = getAuthToken();
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

async function parseError(res: Response): Promise<string> {
  try {
    return ((await res.json()) as { detail?: string }).detail ?? `HTTP ${res.status}`;
  } catch {
    return `HTTP ${res.status}`;
  }
}

export async function fetchPaymentConfig(): Promise<PaymentConfig> {
  const res = await fetch('/api/billing/payment-config');
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as PaymentConfig;
}

export async function fetchPlans(): Promise<Plan[]> {
  const res = await fetch('/api/plans');
  if (!res.ok) throw new Error(await parseError(res));
  return ((await res.json()) as { plans: Plan[] }).plans;
}

export async function fetchSubscription(): Promise<Subscription> {
  const res = await fetch('/api/billing/subscription', { headers: headers() });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as Subscription;
}

export async function createOrder(planId: string): Promise<Order> {
  const res = await fetch('/api/billing/orders', {
    method: 'POST', headers: headers(), body: JSON.stringify({ planId }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as Order;
}

export async function fetchOrders(): Promise<Order[]> {
  const res = await fetch('/api/billing/orders', { headers: headers() });
  if (!res.ok) throw new Error(await parseError(res));
  return ((await res.json()) as { orders: Order[] }).orders;
}

export async function payOrder(orderNo: string): Promise<{ alreadyPaid: boolean }> {
  const res = await fetch('/api/billing/orders/pay', {
    method: 'POST', headers: headers(),
    body: JSON.stringify({ orderNo, txnId: `dev-${Date.now()}` }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as { alreadyPaid: boolean };
}

export async function requestInvoice(
  orderNo: string, title: string, taxNo: string, email: string,
): Promise<{ invoiceNo: string }> {
  const res = await fetch('/api/billing/invoices', {
    method: 'POST', headers: headers(),
    body: JSON.stringify({ orderNo, title, taxNo, email }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as { invoiceNo: string };
}

export async function fetchInvoices(): Promise<Invoice[]> {
  const res = await fetch('/api/billing/invoices', { headers: headers() });
  if (!res.ok) throw new Error(await parseError(res));
  return ((await res.json()) as { invoices: Invoice[] }).invoices;
}

export async function fetchAdminDashboard(adminToken: string, days = 30): Promise<AdminDashboard> {
  const res = await fetch(`/api/admin/dashboard?days=${days}`, {
    headers: { 'X-Admin-Token': adminToken },
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as AdminDashboard;
}
