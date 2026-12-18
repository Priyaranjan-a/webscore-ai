import type {
  EngineStatus,
  HistoryItem,
  ScanResultFull,
  ScanStatusResponse,
} from '../types/webscore';

export function validateUrlClient(raw: string): string | null {
  const value = raw.trim();
  if (!value) return 'Please enter a website URL to analyze.';
  if (/\s/.test(value)) return 'URL must not contain spaces.';

  const candidate = value.includes('://') ? value : `https://${value}`;
  let parsed: URL;
  try {
    parsed = new URL(candidate);
  } catch {
    return 'Please enter a valid website URL (e.g., https://example.com).';
  }

  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    return 'Only http:// and https:// URLs are supported.';
  }
  const host = parsed.hostname.toLowerCase();
  if (!host || host === 'localhost' || host.endsWith('.local') || host.endsWith('.internal')) {
    return 'Local and internal addresses cannot be scanned.';
  }
  if (/^(127\.|10\.|192\.168\.|169\.254\.|0\.|172\.(1[6-9]|2\d|3[01])\.)/.test(host)) {
    return 'Private or loopback IP addresses are blocked for security.';
  }
  if (!host.includes('.') && !/^\d+\.\d+\.\d+\.\d+$/.test(host)) {
    return 'Please enter a complete public domain name (e.g., stripe.com).';
  }
  return null;
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) detail = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
    } catch {
      // ignore JSON parse errors
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function startAnalysis(url: string, forceRefresh = false): Promise<{
  scan_id: string;
  url: string;
  status: string;
  message: string;
}> {
  const res = await fetch('/api/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, force_refresh: forceRefresh }),
  });
  return handleJson(res);
}

export async function fetchScanStatus(scanId: string): Promise<ScanStatusResponse> {
  const res = await fetch(`/api/analyze/${encodeURIComponent(scanId)}`);
  return handleJson(res);
}

export async function fetchScanResults(scanId: string): Promise<ScanResultFull> {
  const res = await fetch(`/api/results/${encodeURIComponent(scanId)}`);
  return handleJson(res);
}

export async function fetchHistory(search = '', category = 'All'): Promise<HistoryItem[]> {
  const params = new URLSearchParams({ limit: '100' });
  if (search.trim()) params.set('search', search.trim());
  if (category && category !== 'All') params.set('category', category);
  const res = await fetch(`/api/history?${params.toString()}`);
  return handleJson(res);
}

export async function deleteHistoryItem(scanId: string): Promise<void> {
  const res = await fetch(`/api/history/${encodeURIComponent(scanId)}`, { method: 'DELETE' });
  await handleJson(res);
}

export async function fetchEngineStatus(): Promise<EngineStatus> {
  const res = await fetch('/api/status');
  return handleJson(res);
}

export function getPdfReportUrl(scanId: string): string {
  return `/api/report/${encodeURIComponent(scanId)}`;
}

export function getWebSocketUrl(scanId: string): string {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/api/ws/${encodeURIComponent(scanId)}`;
}
