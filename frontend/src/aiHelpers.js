export function buildInitialDecisions(recommendations) {
  const decisions = {};
  if (!Array.isArray(recommendations)) return decisions;
  for (const rec of recommendations) {
    if (rec?.id) {
      decisions[rec.id] = 'pending';
    }
  }
  return decisions;
}

export function updateDecision(decisions, recId, status) {
  if (!recId || !['pending', 'approved', 'rejected'].includes(status)) {
    return decisions;
  }
  return { ...decisions, [recId]: status };
}

export function getApprovedColumnActions(recommendations, decisions) {
  if (!Array.isArray(recommendations) || !decisions) return [];
  const actions = [];
  for (const rec of recommendations) {
    if (!rec?.id || !rec.applicable) continue;
    if (decisions[rec.id] !== 'approved') continue;
    const op = rec.proposed_operation;
    if (!op || !op.action_type || op.action_type === 'review_only') continue;
    actions.push({
      action_type: op.action_type,
      missing_strategy: op.missing_strategy || 'none',
      fill_value: op.fill_value ?? null,
      columns: Array.isArray(op.columns) ? op.columns : [],
    });
  }
  return actions;
}

export function buildCleaningPayload(options, recommendations, decisions) {
  const cleanOptions = {
    ...options,
    fill_value: options.fill_value === '' ? null : options.fill_value,
  };
  const approvedActions = getApprovedColumnActions(recommendations, decisions);
  if (approvedActions.length > 0) {
    cleanOptions.column_actions = approvedActions;
  }
  return cleanOptions;
}

export function describeProposedOperation(op) {
  if (!op || !op.action_type) return 'Manual review';
  const cols = Array.isArray(op.columns) && op.columns.length ? op.columns.join(', ') : 'all columns';
  switch (op.action_type) {
    case 'remove_duplicates':
      return 'Remove exact duplicate rows';
    case 'trim_whitespace':
      return `Trim leading/trailing whitespace in ${cols}`;
    case 'fill_missing': {
      const strat = op.missing_strategy || 'none';
      if (strat === 'constant') {
        return `Fill missing ${cols} with constant "${op.fill_value ?? ''}"`;
      }
      if (strat === 'drop_rows') {
        return `Drop rows with missing values in ${cols}`;
      }
      return `Fill missing ${cols} using ${strat}`;
    }
    default:
      return 'Manual review only (no automatic changes)';
  }
}
