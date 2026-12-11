import { useEffect, useState } from 'react';
import { analyzeFile, getDatasets } from './api';

export default function App() {
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function refreshHistory() {
    try { setHistory(await getDatasets()); } catch { /* API may not be started yet */ }
  }
  useEffect(() => { refreshHistory(); }, []);

  async function submit(event) {
    event.preventDefault();
    if (!file) { setError('Please choose a CSV file first.'); return; }
    setBusy(true); setError(''); setResult(null);
    try {
      const data = await analyzeFile(file);
      setResult(data);
      await refreshHistory();
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  const profile = result?.profile;
  return <main className="shell">
    <header className="topbar">
      <div className="brand-mark">D</div>
      <div><div className="brand">DataDoctor</div><div className="tagline">AI-assisted data quality workspace</div></div>
      <span className="status">MVP</span>
    </header>

    <section className="hero">
      <p className="eyebrow">DATA QUALITY · MADE CLEAR</p>
      <h1>Know your data<br/><span>before you use it.</span></h1>
      <p className="intro">Upload a CSV to inspect missing values, duplicate rows and basic email validity. Review the findings before deciding what to clean.</p>
    </section>

    <section className="panel upload-panel">
      <div className="section-heading"><div><p className="eyebrow">STEP 01</p><h2>Analyze a dataset</h2></div><span className="file-type">CSV · up to 20 MB</span></div>
      <form onSubmit={submit}>
        <label className="dropzone">
          <input type="file" accept=".csv,text/csv" onChange={e => { setFile(e.target.files?.[0] || null); setError(''); }} />
          <span className="upload-icon">↑</span>
          <strong>{file ? file.name : 'Choose a CSV file'}</strong>
          <span>{file ? `${(file.size / 1024).toFixed(1)} KB selected` : 'Click to browse your computer'}</span>
        </label>
        <button className="primary" disabled={busy || !file}>{busy ? 'Analyzing…' : 'Analyze dataset'}</button>
      </form>
      {error && <p className="error">{error}</p>}
      <p className="privacy-note">Your original file is analyzed, not overwritten. This starter processes uploads in memory.</p>
    </section>

    {profile && <section className="results">
      <div className="section-heading"><div><p className="eyebrow">ANALYSIS COMPLETE · #{result.datasetId}</p><h2>{result.filename}</h2></div><div className="score"><strong>{profile.quality_score}</strong><span>/ 100</span></div></div>
      <div className="metrics">
        <Metric label="Rows" value={profile.row_count}/>
        <Metric label="Columns" value={profile.column_count}/>
        <Metric label="Missing cells" value={profile.missing_cells}/>
        <Metric label="Duplicate rows" value={profile.duplicate_rows}/>
      </div>
      <div className="panel findings">
        <h3>What we found</h3>
        <p className="muted">{profile.score_formula}</p>
        {profile.suggestions.length ? <ul>{profile.suggestions.map((item, i) => <li key={i}><b>{item.type.replaceAll('_', ' ')}</b><span>{item.message}</span></li>)}</ul> : <p>No issues detected by the current checks.</p>}
        <p className="disclaimer">{profile.validity_note}</p>
      </div>
    </section>}

    <section className="panel history">
      <div className="section-heading"><div><p className="eyebrow">YOUR WORKSPACE</p><h2>Recent analyses</h2></div><button className="secondary" onClick={refreshHistory}>Refresh</button></div>
      {history.length ? <div className="history-list">{history.map(item => <div className="history-row" key={item.id}><div><b>{item.originalFilename}</b><small>{new Date(item.createdAt).toLocaleString()}</small></div><strong>{item.qualityScore?.toFixed(1)} / 100</strong></div>)}</div> : <p className="muted">No saved analyses yet. Your completed analyses will appear here.</p>}
    </section>
    <footer>DataDoctor · React + Spring Boot + Python + MySQL</footer>
  </main>;
}
function Metric({label, value}) {
  return <div className="metric"><span>{label}</span><strong>{value}</strong></div>;
}
