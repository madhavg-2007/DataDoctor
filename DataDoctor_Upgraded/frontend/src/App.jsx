import { useEffect, useState } from 'react';
import { analyzeFile, getDatasets, loginUser, registerUser } from './api';

export default function App() {
  const [user, setUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem('datadoctor_user') || 'null'); } catch { return null; }
  });
  const [mode, setMode] = useState('login');
  const [authForm, setAuthForm] = useState({ name: '', email: '', password: '' });
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function refreshHistory() {
    if (!localStorage.getItem('datadoctor_token')) return;
    try { setHistory(await getDatasets()); } catch (e) { setError(e.message); }
  }
  useEffect(() => { if (user) refreshHistory(); }, [user]);

  async function submitAuth(event) {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const response = mode === 'register' ? await registerUser(authForm) :
        await loginUser({ email: authForm.email, password: authForm.password });
      localStorage.setItem('datadoctor_token', response.token);
      localStorage.setItem('datadoctor_user', JSON.stringify(response.user));
      setUser(response.user); setAuthForm({ name: '', email: '', password: '' });
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  function logout() {
    localStorage.removeItem('datadoctor_token');
    localStorage.removeItem('datadoctor_user');
    setUser(null); setHistory([]); setResult(null); setFile(null); setError('');
  }
  async function submit(event) {
    event.preventDefault();
    if (!file) { setError('Please choose a CSV file first.'); return; }
    setBusy(true); setError(''); setResult(null);
    try { setResult(await analyzeFile(file)); await refreshHistory(); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  return <main className="shell">
    <header className="topbar">
      <div className="brand-mark">D</div>
      <div><div className="brand">DataDoctor</div><div className="tagline">AI-assisted data quality workspace</div></div>
      {user ? <div className="account"><span>{user.name}</span><button className="secondary" onClick={logout}>Sign out</button></div> : <span className="status">SECURE WORKSPACE</span>}
    </header>

    {!user ? <section className="panel auth-panel">
      <p className="eyebrow">YOUR PRIVATE DATA WORKSPACE</p>
      <h1>{mode === 'login' ? 'Welcome back.' : 'Create your account.'}</h1>
      <p className="intro">Sign in to analyze datasets and view only the analysis history associated with your account.</p>
      <form onSubmit={submitAuth}>
        {mode === 'register' && <label className="field">Full name<input required maxLength="100" value={authForm.name} onChange={e => setAuthForm({...authForm, name:e.target.value})} placeholder="Your name"/></label>}
        <label className="field">Email<input required type="email" value={authForm.email} onChange={e => setAuthForm({...authForm, email:e.target.value})} placeholder="you@example.com"/></label>
        <label className="field">Password<input required type="password" minLength="8" maxLength="72" value={authForm.password} onChange={e => setAuthForm({...authForm, password:e.target.value})} placeholder="At least 8 characters"/></label>
        <button className="primary" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
      </form>
      <p className="muted switch-auth">{mode === 'login' ? "New to DataDoctor?" : 'Already have an account?'} <button className="text-button" onClick={() => {setMode(mode === 'login' ? 'register' : 'login');setError('');}}>{mode === 'login' ? 'Create an account' : 'Sign in'}</button></p>
      {error && <p className="error">{error}</p>}
    </section> : <>
      <section className="hero">
        <p className="eyebrow">DATA QUALITY · MADE CLEAR</p>
        <h1>Know your data<br/><span>before you use it.</span></h1>
        <p className="intro">Upload a CSV to inspect missing values, duplicate rows and basic email validity. Review the findings before deciding what to clean.</p>
      </section>
      <section className="panel upload-panel">
        <div className="section-heading"><div><p className="eyebrow">STEP 01</p><h2>Analyze a dataset</h2></div><span className="file-type">CSV · up to 20 MB</span></div>
        <form onSubmit={submit}>
          <label className="dropzone"><input type="file" accept=".csv,text/csv" onChange={e => {setFile(e.target.files?.[0] || null);setError('');}}/>
            <span className="upload-icon">↑</span><strong>{file ? file.name : 'Choose a CSV file'}</strong>
            <span>{file ? `${(file.size / 1024).toFixed(1)} KB selected` : 'Click to browse your computer'}</span>
          </label>
          <button className="primary" disabled={busy || !file}>{busy ? 'Analyzing…' : 'Analyze dataset'}</button>
        </form>
        {error && <p className="error">{error}</p>}
        <p className="privacy-note">Your original file is analyzed, not overwritten. Each saved analysis is linked to your account.</p>
      </section>
      {profileSection(result, history, refreshHistory)}
    </>}
    <footer>DataDoctor · React + Spring Boot + Python + MySQL</footer>
  </main>;
}

function profileSection(result, history, refreshHistory) {
  const profile = result?.profile;
  return <>
    {profile && <section className="results">
      <div className="section-heading"><div><p className="eyebrow">ANALYSIS COMPLETE · #{result.datasetId}</p><h2>{result.filename}</h2></div><div className="score"><strong>{profile.quality_score}</strong><span>/ 100</span></div></div>
      <div className="metrics">
        <Metric label="Rows" value={profile.row_count}/><Metric label="Columns" value={profile.column_count}/>
        <Metric label="Missing cells" value={profile.missing_cells}/><Metric label="Duplicate rows" value={profile.duplicate_rows}/>
      </div>
      <div className="panel findings"><h3>What we found</h3><p className="muted">{profile.score_formula}</p>
        {profile.suggestions.length ? <ul>{profile.suggestions.map((item,i)=><li key={i}><b>{item.type.replaceAll('_',' ')}</b><span>{item.message}</span></li>)}</ul> : <p>No issues detected by the current checks.</p>}
        <p className="disclaimer">{profile.validity_note}</p>
      </div>
    </section>}
    <section className="panel history">
      <div className="section-heading"><div><p className="eyebrow">YOUR WORKSPACE</p><h2>Recent analyses</h2></div><button className="secondary" onClick={refreshHistory}>Refresh</button></div>
      {history.length ? <div className="history-list">{history.map(item=><div className="history-row" key={item.id}><div><b>{item.originalFilename}</b><small>{new Date(item.createdAt).toLocaleString()}</small></div><strong>{Number(item.qualityScore).toFixed(1)} / 100</strong></div>)}</div> : <p className="muted">No saved analyses yet. Your completed analyses will appear here.</p>}
    </section>
  </>;
}
function Metric({label,value}) { return <div className="metric"><span>{label}</span><strong>{value}</strong></div>; }
