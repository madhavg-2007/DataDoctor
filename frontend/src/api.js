const API = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080/api';

export async function analyzeFile(file) {
  const body = new FormData();
  body.append('file', file);
  const response = await fetch(`${API}/datasets/analyze`, { method: 'POST', body });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || data.detail || 'Analysis failed');
  return data;
}
export async function getDatasets() {
  const response = await fetch(`${API}/datasets`);
  if (!response.ok) throw new Error('Could not load dataset history');
  return response.json();
}
