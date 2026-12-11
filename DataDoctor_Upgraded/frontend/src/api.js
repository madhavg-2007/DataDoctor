const API = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080/api';

function authHeaders() {
  const token = localStorage.getItem('datadoctor_token');
  return token ? { Authorization: `Bearer ${token}` } : {};
}
async function readResponse(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || data.message || data.detail || 'Request failed');
  return data;
}
export async function registerUser(payload) {
  return readResponse(await fetch(`${API}/auth/register`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
  }));
}
export async function loginUser(payload) {
  return readResponse(await fetch(`${API}/auth/login`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
  }));
}
export async function analyzeFile(file) {
  const body = new FormData();
  body.append('file', file);
  return readResponse(await fetch(`${API}/datasets/analyze`, {
    method: 'POST', headers: authHeaders(), body
  }));
}
export async function getDatasets() {
  return readResponse(await fetch(`${API}/datasets`, { headers: authHeaders() }));
}
