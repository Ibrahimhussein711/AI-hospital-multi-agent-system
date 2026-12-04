// Shared API helper. The backend's API key is optional; when it is enabled,
// build the dashboard with VITE_API_KEY=<key> (see frontend/.env.example).
const API_KEY = (import.meta.env.VITE_API_KEY || '').trim();

export function withApiKey(init = {}) {
  const headers = new Headers(init.headers || {});
  if (API_KEY) headers.set('X-API-Key', API_KEY);
  return { ...init, headers };
}

export function apiFetch(input, init = {}) {
  return fetch(input, withApiKey(init));
}
