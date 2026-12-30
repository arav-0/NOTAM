const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

export async function apiRequest(path, options = {}) {
  const res = await fetch(`${API_BASE}/api/v1${path}`, options);
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Request failed: ${res.status}`);
  }
  return res.json();
}

export const api = {
  health: () => apiRequest('/health'),
  bootstrapDemo: () => apiRequest('/demo/bootstrap', { method: 'POST' }),
  simulateNewNotam: () => apiRequest('/demo/simulate-new-notam', { method: 'POST' }),
  runEvaluation: () => apiRequest('/evaluation/metrics'),
  listNotams: (params = '') => apiRequest(`/notams${params}`),
  getNotamHistory: (id) => apiRequest(`/notams/${id}/history`),
  parseNotam: (raw_text) =>
    apiRequest('/notams/parse', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_text, save: false }),
    }),
  uploadNotams: (formData) =>
    apiRequest('/notams/upload', { method: 'POST', body: formData }),
  listFlights: () => apiRequest('/flights'),
  createFlight: (payload) =>
    apiRequest('/flights', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  analyseFlight: (id) => apiRequest(`/flights/${id}/analyse`, { method: 'POST' }),
  getFlightRisk: (id) => apiRequest(`/flights/${id}/risk`),
  getFlightMap: (id) => apiRequest(`/flights/${id}/map`),
  deduplicate: () =>
    apiRequest('/intelligence/deduplicate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    }),
  detectConflicts: () =>
    apiRequest('/intelligence/conflicts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    }),
  startMonitor: (flight_id) =>
    apiRequest('/monitor/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ flight_id, poll_interval_seconds: 15 }),
    }),
  stopMonitor: (flight_id) =>
    apiRequest('/monitor/stop', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ flight_id }),
    }),
  listAlerts: () => apiRequest('/alerts'),
};
