import { useState } from 'react';
import { describeProposedOperation } from '../aiHelpers';

const STARTER_QUESTIONS = [
  'Which columns have the riskiest quality issues?',
  'Why are these anomalies flagged?',
  'What order of cleaning operations do you recommend?',
];

export default function AiAssistantPanel({
  datasetId,
  aiAnalysis,
  aiLoading,
  aiError,
  decisions,
  approvedCount,
  qaHistory,
  qaLoading,
  qaError,
  busy,
  onRefreshAi,
  onDecisionChange,
  onPreviewApproved,
  onAskQuestion,
}) {
  const [question, setQuestion] = useState('');

  async function handleAskSubmit(event) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || qaLoading) return;
    const ok = await onAskQuestion(trimmed);
    if (ok) setQuestion('');
  }

  const recommendations = aiAnalysis?.recommendations || [];
  const anomalies = aiAnalysis?.anomalies || [];
  const columnInsights = aiAnalysis?.column_insights || [];

  return (
    <section className="panel ai-panel" aria-label="AI Quality Assistant">
      <div className="section-heading">
        <div>
          <p className="eyebrow">AI-ASSISTED INSIGHTS · DATASET #{datasetId}</p>
          <h2>AI Quality Assistant</h2>
        </div>
        <div className="ai-heading-actions">
          <span className="ai-badge">
            {aiAnalysis?.available ? `Gemini (${aiAnalysis.model})` : 'AI Layer'}
          </span>
          <button
            type="button"
            className="secondary"
            disabled={aiLoading || busy}
            onClick={onRefreshAi}
          >
            {aiLoading ? 'Analyzing…' : 'Refresh AI'}
          </button>
        </div>
      </div>

      <p className="muted ai-distinction-note">
        AI suggestions are advisory and separate from the deterministic rule checks above.
        No AI recommendation is applied until you explicitly approve it and preview or export.
      </p>

      {aiLoading && (
        <div className="ai-status-card" role="status">
          Analyzing column types, anomalies, and safe cleaning strategies with AI…
        </div>
      )}

      {!aiLoading && aiError && (
        <div className="ai-unavailable-card" role="alert">
          <strong>AI analysis failed</strong>
          <p>{aiError}</p>
        </div>
      )}

      {!aiLoading && !aiError && aiAnalysis && !aiAnalysis.available && (
        <div className="ai-unavailable-card" role="status">
          <strong>AI Assistant unavailable ({aiAnalysis.status})</strong>
          <p>{aiAnalysis.message}</p>
        </div>
      )}

      {!aiLoading && aiAnalysis?.available && (
        <>
          {aiAnalysis.summary && (
            <div className="ai-summary-box">
              <strong>AI Quality Summary</strong>
              <p>{aiAnalysis.summary}</p>
              {aiAnalysis.privacy_note && (
                <small className="muted">{aiAnalysis.privacy_note}</small>
              )}
            </div>
          )}

          {anomalies.length > 0 && (
            <div className="ai-subsection">
              <h3>Anomalies &amp; suspicious values</h3>
              <div className="ai-cards-grid">
                {anomalies.map((item, idx) => (
                  <div className="ai-card" key={`${item.title}-${idx}`}>
                    <div className="ai-card-top">
                      <strong>{item.title}</strong>
                      <span className={`severity-pill severity-${item.severity || 'medium'}`}>
                        {(item.severity || 'medium').toUpperCase()}
                      </span>
                    </div>
                    <div className="ai-card-meta">
                      {item.column && <span>Column: <b>{item.column}</b></span>}
                      {item.affected_count_estimate && (
                        <span>Affected: <b>{item.affected_count_estimate}</b></span>
                      )}
                    </div>
                    <p>{item.explanation}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {columnInsights.length > 0 && (
            <div className="ai-subsection">
              <h3>Column understanding</h3>
              <div className="ai-columns-list">
                {columnInsights.map((col, idx) => (
                  <div className="ai-column-row" key={`${col.column}-${idx}`}>
                    <div className="ai-column-header">
                      <b>{col.column}</b>
                      <span className="ai-chip">{col.inferred_role || col.data_type}</span>
                      {col.data_type && <span className="muted">{col.data_type}</span>}
                    </div>
                    <p>{col.explanation}</p>
                    {Array.isArray(col.issues) && col.issues.length > 0 && (
                      <div className="ai-issue-tags">
                        {col.issues.map((issue, i) => (
                          <span className="ai-issue-tag" key={i}>{issue}</span>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="ai-subsection">
            <h3>Recommended cleaning actions</h3>
            {recommendations.length === 0 ? (
              <p className="muted">No additional AI cleaning recommendations for this dataset.</p>
            ) : (
              <div className="ai-recommendations-list">
                {recommendations.map((rec) => {
                  const status = decisions[rec.id] || 'pending';
                  return (
                    <div className={`ai-rec-card ai-rec-${status}`} key={rec.id}>
                      <div className="ai-card-top">
                        <div>
                          <strong>{rec.title}</strong>
                          <div className="ai-card-meta">
                            <span className="ai-chip">{describeProposedOperation(rec.proposed_operation)}</span>
                            <span className="muted">Confidence: {rec.confidence}</span>
                          </div>
                        </div>
                        <span className={`decision-pill decision-${status}`}>
                          {rec.applicable
                            ? status === 'approved'
                              ? 'Approved'
                              : status === 'rejected'
                                ? 'Rejected'
                                : 'Pending approval'
                            : status === 'rejected'
                              ? 'Dismissed'
                              : 'Review only'}
                        </span>
                      </div>
                      <p className="ai-reason"><b>Why:</b> {rec.reason}</p>
                      {rec.impact && <p className="ai-impact"><b>Impact:</b> {rec.impact}</p>}
                      <div className="ai-rec-actions">
                        {rec.applicable ? (
                          <>
                            <button
                              type="button"
                              className={status === 'approved' ? 'approve-btn active' : 'approve-btn'}
                              disabled={busy}
                              onClick={() => onDecisionChange(rec.id, status === 'approved' ? 'pending' : 'approved')}
                            >
                              {status === 'approved' ? '✓ Approved' : 'Approve'}
                            </button>
                            <button
                              type="button"
                              className={status === 'rejected' ? 'reject-btn active' : 'reject-btn'}
                              disabled={busy}
                              onClick={() => onDecisionChange(rec.id, status === 'rejected' ? 'pending' : 'rejected')}
                            >
                              {status === 'rejected' ? '✕ Rejected' : 'Reject'}
                            </button>
                          </>
                        ) : (
                          <button
                            type="button"
                            className="secondary"
                            disabled={busy}
                            onClick={() => onDecisionChange(rec.id, status === 'rejected' ? 'pending' : 'rejected')}
                          >
                            {status === 'rejected' ? 'Restore note' : 'Acknowledge & hide'}
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {approvedCount > 0 && (
              <div className="ai-apply-bar">
                <span>
                  <b>{approvedCount}</b> approved AI recommendation(s) ready for non-destructive preview.
                </span>
                <button
                  type="button"
                  className="secondary"
                  disabled={busy}
                  onClick={onPreviewApproved}
                >
                  Preview approved AI changes
                </button>
              </div>
            )}
          </div>
        </>
      )}

      <div className="ai-subsection ai-qa-section">
        <h3>Ask AI about dataset quality</h3>
        <div className="ai-starter-chips">
          {STARTER_QUESTIONS.map((sample) => (
            <button
              key={sample}
              type="button"
              className="chip-button"
              disabled={qaLoading}
              onClick={() => setQuestion(sample)}
            >
              {sample}
            </button>
          ))}
        </div>
        <form className="ai-qa-form" onSubmit={handleAskSubmit}>
          <input
            type="text"
            maxLength={500}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question about missing values, anomalies, or cleaning..."
          />
          <button
            type="submit"
            className="secondary"
            disabled={qaLoading || !question.trim()}
          >
            {qaLoading ? 'Asking…' : 'Ask AI'}
          </button>
        </form>
        {qaError && <p className="error">{qaError}</p>}
        {qaHistory.length > 0 && (
          <div className="ai-qa-history">
            {qaHistory.map((item, idx) => (
              <div className="ai-qa-item" key={idx}>
                <div className="ai-qa-q">Q: {item.question}</div>
                {item.available ? (
                  <div className="ai-qa-a">
                    <p>{item.answer}</p>
                    {Array.isArray(item.referenced_columns) && item.referenced_columns.length > 0 && (
                      <small className="muted">
                        Referenced columns: {item.referenced_columns.join(', ')}
                      </small>
                    )}
                  </div>
                ) : (
                  <div className="ai-unavailable-inline">{item.message}</div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
