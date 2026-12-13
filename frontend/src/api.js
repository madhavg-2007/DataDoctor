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

export async function previewCleaning(datasetId, options) {
  return readResponse(await fetch(`${API}/datasets/${datasetId}/preview`, {
    method: 'POST', headers: { ...authHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify(options)
  }));
}

export async function downloadCleaned(datasetId, options, format = 'csv') {
  const response = await fetch(`${API}/datasets/${datasetId}/export`, {
    method: 'POST', headers: { ...authHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify({ options, format })
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.error || data.message || data.detail || 'Could not export cleaned dataset');
  }
  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition') || '';
  const match = disposition.match(/filename="?([^";]+)"?/i);
  const filename = match?.[1] || `datadoctor-cleaned.${format}`;
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}


export async function getDatasetExports(datasetId) {
  return readResponse(await fetch(`${API}/datasets/${datasetId}/exports`, {
    headers: authHeaders()
  }));
}

export async function downloadExport(exportId) {
  const response = await fetch(`${API}/exports/${exportId}/download`, {
    headers: authHeaders()
  });

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.error || data.message || data.detail || 'Could not download export');
  }

  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition') || '';
  const match = disposition.match(/filename="?([^";]+)"?/i);
  const filename = match?.[1] || `datadoctor-export-${exportId}`;
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export async function getAiRecommendations(datasetId) {
  return readResponse(await fetch(`${API}/datasets/${datasetId}/ai/recommendations`, {
    method: 'POST',
    headers: authHeaders()
  }));
}

export async function askDatasetAi(datasetId, question) {
  return readResponse(await fetch(`${API}/datasets/${datasetId}/ai/ask`, {
    method: 'POST',
    headers: { ...authHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify({ question })
  }));
}
