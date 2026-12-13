import { useEffect, useState } from 'react';
import {
  analyzeFile,
  askDatasetAi,
  downloadCleaned,
  downloadExport,
  getAiRecommendations,
  getDatasetExports,
  getDatasets,
  loginUser,
  previewCleaning,
  registerUser,
} from './api';
import {
  buildCleaningPayload,
  buildInitialDecisions,
  getApprovedColumnActions,
  updateDecision,
} from './aiHelpers';
import AiAssistantPanel from './components/AiAssistantPanel';

const DEFAULT_OPTIONS = { remove_duplicates: false, missing_strategy: 'none', fill_value: '', preview_rows: 20 };

export default function App() {
  const [user, setUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem('datadoctor_user') || 'null'); } catch { return null; }
  });
  const [mode, setMode] = useState('login');
  const [authForm, setAuthForm] = useState({ name: '', email: '', password: '' });
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [exportHistory, setExportHistory] = useState([]);
  const [loadingExports, setLoadingExports] = useState(false);
  const [downloadingExportId, setDownloadingExportId] = useState(null);
  const [options, setOptions] = useState(DEFAULT_OPTIONS);
  const [preview, setPreview] = useState(null);
  const [exportFormat, setExportFormat] = useState('csv');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [aiAnalysis, setAiAnalysis] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState('');
  const [aiDecisions, setAiDecisions] = useState({});
  const [qaHistory, setQaHistory] = useState([]);
  const [qaLoading, setQaLoading] = useState(false);
  const [qaError, setQaError] = useState('');

  async function refreshHistory() {
    if (!localStorage.getItem('datadoctor_token')) return;
    try {
      const datasets = await getDatasets();
      setHistory(datasets);
      setLoadingExports(true);
      const exportGroups = await Promise.all(
        datasets.map(async dataset => {
          try {
            const records = await getDatasetExports(dataset.id);
            return (Array.isArray(records) ? records : []).map(record => ({
              ...record,
              datasetName: dataset.originalFilename || `Dataset #${dataset.id}`
            }));
          } catch (error) {
            return [{ _loadError: error.message, datasetId: dataset.id,
              datasetName: dataset.originalFilename || `Dataset #${dataset.id}` }];
          }
        })
      );
      setExportHistory(exportGroups.flat().sort(
        (a, b) => new Date(b.createdAt || 0) - new Date(a.createdAt || 0)
      ));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoadingExports(false);
    }
  }

  async function handleExportDownload(record) {
    setDownloadingExportId(record.id);
    setError('');
    try {
      await downloadExport(record.id);
      setNotice(`Downloaded ${record.filename || 'export'} successfully.`);
    } catch (e) {
      setError(e.message);
    } finally {
      setDownloadingExportId(null);
    }
  }
  useEffect(() => { if (user) refreshHistory(); }, [user]);

  async function submitAuth(event) {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const response = mode === 'register' ? await registerUser(authForm) : await loginUser({ email: authForm.email, password: authForm.password });
      localStorage.setItem('datadoctor_token', response.token);
      localStorage.setItem('datadoctor_user', JSON.stringify(response.user));
      setUser(response.user); setAuthForm({ name: '', email: '', password: '' });
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  function resetAiState() {
    setAiAnalysis(null);
    setAiLoading(false);
    setAiError('');
    setAiDecisions({});
    setQaHistory([]);
    setQaLoading(false);
    setQaError('');
  }

  async function fetchAiInsights(datasetId) {
    if (!datasetId) return;
    setAiLoading(true);
    setAiError('');
    try {
      const response = await getAiRecommendations(datasetId);
      setAiAnalysis(response);
      setAiDecisions(buildInitialDecisions(response?.recommendations));
    } catch (e) {
      setAiError(e.message || 'Could not retrieve AI analysis.');
    } finally {
      setAiLoading(false);
    }
  }

  function handleDecisionChange(recId, nextStatus) {
    setAiDecisions((prev) => updateDecision(prev, recId, nextStatus));
    setPreview(null);
  }

  function clearApprovedAiActions() {
    setAiDecisions((prev) => {
      const next = { ...prev };
      Object.keys(next).forEach((key) => {
        if (next[key] === 'approved') next[key] = 'pending';
      });
      return next;
    });
    setPreview(null);
  }

  async function handleAskQuestion(question) {
    if (!result?.datasetId) return false;
    setQaLoading(true);
    setQaError('');
    try {
      const response = await askDatasetAi(result.datasetId, question);
      setQaHistory((prev) => [{ question, ...response }, ...prev]);
      return true;
    } catch (e) {
      setQaError(e.message || 'Could not submit your question.');
      return false;
    } finally {
      setQaLoading(false);
    }
  }

  function logout() {
    localStorage.removeItem('datadoctor_token'); localStorage.removeItem('datadoctor_user');
    setUser(null); setHistory([]); setExportHistory([]); setResult(null); setPreview(null); setFile(null); setError(''); setNotice('');
    resetAiState();
  }

  async function submit(event) {
    event.preventDefault();
    if (!file) { setError('Please choose a CSV or XLSX file first.'); return; }
    setBusy(true); setError(''); setNotice(''); setResult(null); setPreview(null);
    resetAiState();
    try {
      const analyzed = await analyzeFile(file);
      setResult(analyzed);
      await refreshHistory();
      setOptions(DEFAULT_OPTIONS);
      fetchAiInsights(analyzed.datasetId);
    }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  async function runPreview() {
    if (!result?.datasetId) return;
    setBusy(true); setError(''); setNotice(''); setPreview(null);
    const cleanOptions = buildCleaningPayload(options, aiAnalysis?.recommendations, aiDecisions);
    try { setPreview(await previewCleaning(result.datasetId, cleanOptions)); setNotice('Preview generated. Your original dataset remains unchanged.'); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  async function exportCleaned() {
    if (!result?.datasetId || !preview) return;
    setBusy(true); setError(''); setNotice('');
    const cleanOptions = buildCleaningPayload(options, aiAnalysis?.recommendations, aiDecisions);
    try {
      await downloadCleaned(result.datasetId, cleanOptions, exportFormat);
      await refreshHistory();
      setNotice(`Cleaned ${exportFormat.toUpperCase()} file downloaded.`);
    }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  const approvedAiActions = getApprovedColumnActions(aiAnalysis?.recommendations, aiDecisions);

  function downloadCleaningReport() {
    if (!result || !preview) return;
    const report = {
      generatedAt: new Date().toISOString(),
      datasetId: result.datasetId,
      filename: result.filename,
      originalProfile: {
        rowCount: result.profile.row_count,
        columnCount: result.profile.column_count,
        missingCells: result.profile.missing_cells,
        duplicateRows: result.profile.duplicate_rows,
        invalidEmails: result.profile.invalid_email_count,
        qualityScore: result.profile.quality_score,
      },
      cleaningSummary: preview.summary,
      approvedAiRecommendations: (aiAnalysis?.recommendations || []).filter(
        (rec) => aiDecisions[rec.id] === 'approved'
      ),
    };
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    const stem = String(result.filename || 'dataset').replace(/\.(csv|xlsx)$/i, '');
    anchor.download = `${stem}-cleaning-report.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
    setNotice('Cleaning report downloaded.');
  }

  return <main className="shell">
    <header className="topbar">
      <div className="brand-mark">D</div>
      <div><div className="brand">DataDoctor</div><div className="tagline">AI-assisted data quality workspace</div></div>
      {user ? <div className="account"><span>{user.name}</span><button className="secondary" onClick={logout}>Sign out</button></div> : <span className="status">SECURE WORKSPACE</span>}
    </header>

    {!user ? <section className="panel auth-panel">
      <p className="eyebrow">YOUR PRIVATE DATA WORKSPACE</p><h1>{mode === 'login' ? 'Welcome back.' : 'Create your account.'}</h1>
      <p className="intro">Sign in to analyze datasets and view only the analysis history associated with your account.</p>
      <form onSubmit={submitAuth}>
        {mode === 'register' && <label className="field">Full name<input required maxLength="100" value={authForm.name} onChange={e => setAuthForm({...authForm, name:e.target.value})} placeholder="Your name"/></label>}
        <label className="field">Email<input required type="email" value={authForm.email} onChange={e => setAuthForm({...authForm, email:e.target.value})} placeholder="you@example.com"/></label>
        <label className="field">Password<input required type="password" minLength="8" maxLength="72" value={authForm.password} onChange={e => setAuthForm({...authForm, password:e.target.value})} placeholder="At least 8 characters"/></label>
        <button className="primary" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
      </form>
      <p className="muted switch-auth">{mode === 'login' ? 'New to DataDoctor?' : 'Already have an account?'} <button className="text-button" onClick={() => {setMode(mode === 'login' ? 'register' : 'login');setError('');}}>{mode === 'login' ? 'Create an account' : 'Sign in'}</button></p>
      {error && <p className="error">{error}</p>}
    </section> : <>
      <section className="hero"><p className="eyebrow">DATA QUALITY · MADE CLEAR</p><h1>Know your data<br/><span>before you use it.</span></h1>
        <p className="intro">Upload a CSV or Excel workbook, inspect data quality, preview transparent cleaning changes, and export only after reviewing them.</p></section>
      <section className="panel upload-panel">
        <div className="section-heading"><div><p className="eyebrow">STEP 01</p><h2>Analyze a dataset</h2></div><span className="file-type">CSV / XLSX · up to 20 MB</span></div>
        <form onSubmit={submit}>
          <label className="dropzone"><input type="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={e => {setFile(e.target.files?.[0] || null);setError('');setPreview(null);}}/>
            <span className="upload-icon">↑</span><strong>{file ? file.name : 'Choose a CSV or XLSX file'}</strong><span>{file ? `${(file.size / 1024).toFixed(1)} KB selected` : 'Click to browse your computer'}</span>
          </label><button className="primary" disabled={busy || !file}>{busy ? 'Working…' : 'Analyze dataset'}</button>
        </form>
        {error && <p className="error">{error}</p>}{notice && <p className="success-note">{notice}</p>}
        <p className="privacy-note">The original file is preserved. Cleaning is performed on a separate preview and never overwrites your upload.</p>
      </section>
      {result && <>
        <section className="results">
          <div className="section-heading"><div><p className="eyebrow">ANALYSIS COMPLETE · #{result.datasetId}</p><h2>{result.filename}</h2></div><div className="score"><strong>{result.profile.quality_score}</strong><span>/ 100</span></div></div>
          <div className="metrics"><Metric label="Rows" value={result.profile.row_count}/><Metric label="Columns" value={result.profile.column_count}/><Metric label="Missing cells" value={result.profile.missing_cells}/><Metric label="Duplicate rows" value={result.profile.duplicate_rows}/></div>
          <div className="panel findings">
            <div className="findings-header">
              <h3>What we found</h3>
              <span className="rule-badge">Deterministic Rules</span>
            </div>
            <p className="muted">{result.profile.score_formula}</p>
            {result.profile.suggestions.length ? <ul>{result.profile.suggestions.map((item,i)=><li key={i}><b>{item.type.replaceAll('_',' ')}</b><span>{item.message}</span></li>)}</ul> : <p>No issues detected by the current checks.</p>}
            <p className="disclaimer">{result.profile.validity_note}</p>
          </div>
        </section>
        <AiAssistantPanel
          datasetId={result.datasetId}
          aiAnalysis={aiAnalysis}
          aiLoading={aiLoading}
          aiError={aiError}
          decisions={aiDecisions}
          approvedCount={approvedAiActions.length}
          qaHistory={qaHistory}
          qaLoading={qaLoading}
          qaError={qaError}
          busy={busy}
          onRefreshAi={() => fetchAiInsights(result.datasetId)}
          onDecisionChange={handleDecisionChange}
          onPreviewApproved={runPreview}
          onAskQuestion={handleAskQuestion}
        />
        <section className="panel cleaning-panel">
          <div className="section-heading"><div><p className="eyebrow">STEP 02</p><h2>Review cleaning options</h2></div><span className="file-type">Non-destructive preview</span></div>
          {approvedAiActions.length > 0 && (
            <div className="ai-approved-banner">
              <span>Including <b>{approvedAiActions.length}</b> explicitly approved AI recommendation(s) in preview &amp; export.</span>
              <button type="button" className="text-button" onClick={clearApprovedAiActions}>Clear AI approvals</button>
            </div>
          )}
          <div className="options-grid">
            <label className="check-field"><input type="checkbox" checked={options.remove_duplicates} onChange={e => setOptions({...options, remove_duplicates:e.target.checked})}/> Remove exact duplicate rows</label>
            <label className="field">Missing-value strategy<select value={options.missing_strategy} onChange={e => setOptions({...options, missing_strategy:e.target.value})}><option value="none">Leave missing values unchanged</option><option value="drop_rows">Drop rows with missing selected values</option><option value="mean">Fill numeric values with mean</option><option value="median">Fill numeric values with median</option><option value="mode">Fill with most frequent value</option><option value="constant">Fill with a constant</option></select></label>
            {options.missing_strategy === 'constant' && <label className="field">Constant fill value<input value={options.fill_value} onChange={e => setOptions({...options, fill_value:e.target.value})} placeholder="e.g. Unknown"/></label>}
          </div>
          <button className="primary" disabled={busy || (options.missing_strategy === 'constant' && !options.fill_value.trim())} onClick={runPreview}>{busy ? 'Preparing preview…' : 'Generate cleaning preview'}</button>
          {preview && <div className="preview-area">
            <h3>Original vs. Cleaned Comparison</h3>
            <div className="metrics"><Metric label="Original rows" value={preview.summary.original_row_count}/><Metric label="Cleaned preview rows" value={preview.summary.preview_row_count}/><Metric label="Duplicates removed" value={preview.summary.changes.duplicates_removed}/><Metric label="Missing values filled" value={preview.summary.changes.missing_values_filled}/></div>
            <p className="muted">
              Original missing cells: {result.profile.missing_cells} · Rows removed for missing values: {preview.summary.changes.rows_removed_for_missing_values || 0} · Whitespace cells trimmed: {preview.summary.changes.whitespace_trimmed || 0} · Invalid email-like values flagged (never altered): {preview.summary.changes.invalid_emails_flagged}. Preview shows up to {options.preview_rows} rows.
            </p>
            <div className="table-wrap"><table><thead><tr>{preview.preview_columns.map(col=><th key={col}>{col}</th>)}</tr></thead><tbody>{preview.preview_data.map((row,i)=><tr key={i}>{preview.preview_columns.map(col=><td key={col}>{row[col] == null ? '—' : String(row[col])}</td>)}</tr>)}</tbody></table></div>
            {preview.preview_truncated && <p className="muted">Preview truncated. The downloaded file will contain all processed rows.</p>}
            <div className="export-row"><label className="field">Export format<select value={exportFormat} onChange={e => setExportFormat(e.target.value)}><option value="csv">CSV</option><option value="xlsx">Excel (.xlsx)</option></select></label><button className="primary" disabled={busy} onClick={exportCleaned}>Approve &amp; download cleaned file</button></div>
            <button type="button" className="secondary" disabled={busy} onClick={downloadCleaningReport}>Download cleaning report (.json)</button>
          </div>}
        </section>
      </>}
      <section className="panel history"><div className="section-heading"><div><p className="eyebrow">YOUR WORKSPACE</p><h2>Recent analyses</h2></div><button className="secondary" onClick={refreshHistory}>Refresh</button></div>
        {history.length ? <div className="history-list">{history.map(item=><div className="history-row" key={item.id}><div><b>{item.originalFilename}</b><small>{new Date(item.createdAt).toLocaleString()}</small></div><strong>{Number(item.qualityScore).toFixed(1)} / 100</strong></div>)}</div> : <p className="muted">No saved analyses yet. Your completed analyses will appear here.</p>}
      </section>
      <section className="panel history export-history">
        <div className="section-heading">
          <div><p className="eyebrow">YOUR DOWNLOADS</p><h2>Export History</h2></div>
          <button className="secondary" onClick={refreshHistory} disabled={loadingExports}>
            {loadingExports ? 'Refreshing…' : 'Refresh'}
          </button>
        </div>
        {loadingExports && exportHistory.length === 0 ? (
          <p className="muted">Loading your export history…</p>
        ) : exportHistory.length ? (
          <div className="export-history-list">
            {exportHistory.map((record, index) => (
              <div className="export-history-row" key={record.id || `error-${record.datasetId}-${index}`}>
                <div className="export-file-icon">{record.format ? record.format.toUpperCase() : '!'}</div>
                <div className="export-file-details">
                  <b>{record.filename || record.datasetName}</b>
                  <small>{record.datasetName}</small>
                  <small>
                    {record.createdAt ? new Date(record.createdAt).toLocaleString() : 'Date unavailable'}
                    {record.fileSizeBytes != null ? ` · ${(Number(record.fileSizeBytes) / 1024).toFixed(1)} KB` : ''}
                  </small>
                  {record._loadError && <small className="error">{record._loadError}</small>}
                </div>
                {record.id && (
                  <button className="secondary download-button"
                    disabled={downloadingExportId === record.id}
                    onClick={() => handleExportDownload(record)}>
                    {downloadingExportId === record.id ? 'Downloading…' : '↓ Download'}
                  </button>
                )}
              </div>
            ))}
          </div>
        ) : (
          <p className="muted">No exports yet. Approve and download a cleaned dataset to see it here.</p>
        )}
      </section>
    </>}
    <footer>DataDoctor · React + Spring Boot + Python + MySQL</footer>
  </main>;
}

function Metric({label,value}) { return <div className="metric"><span>{label}</span><strong>{value}</strong></div>; }
