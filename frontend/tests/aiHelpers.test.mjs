import test from 'node:test';
import assert from 'node:assert/strict';
import {
  buildCleaningPayload,
  buildInitialDecisions,
  describeProposedOperation,
  getApprovedColumnActions,
  updateDecision,
} from '../src/aiHelpers.js';

const sampleRecommendations = [
  {
    id: 'rec-1',
    applicable: true,
    proposed_operation: {
      action_type: 'fill_missing',
      missing_strategy: 'median',
      columns: ['age'],
    },
  },
  {
    id: 'rec-2',
    applicable: true,
    proposed_operation: {
      action_type: 'remove_duplicates',
      columns: [],
    },
  },
  {
    id: 'rec-3',
    applicable: false,
    proposed_operation: {
      action_type: 'review_only',
      columns: ['email'],
    },
  },
];

test('initializes all recommendations as pending and applies none without approval', () => {
  const decisions = buildInitialDecisions(sampleRecommendations);
  assert.deepEqual(decisions, {
    'rec-1': 'pending',
    'rec-2': 'pending',
    'rec-3': 'pending',
  });
  assert.deepEqual(getApprovedColumnActions(sampleRecommendations, decisions), []);

  const payload = buildCleaningPayload(
    { remove_duplicates: false, missing_strategy: 'none', fill_value: '' },
    sampleRecommendations,
    decisions
  );
  assert.equal(payload.fill_value, null);
  assert.equal('column_actions' in payload, false);
});

test('includes only explicitly approved applicable recommendations', () => {
  let decisions = buildInitialDecisions(sampleRecommendations);
  decisions = updateDecision(decisions, 'rec-1', 'approved');
  decisions = updateDecision(decisions, 'rec-2', 'rejected');
  decisions = updateDecision(decisions, 'rec-3', 'approved');

  const actions = getApprovedColumnActions(sampleRecommendations, decisions);
  assert.equal(actions.length, 1);
  assert.equal(actions[0].action_type, 'fill_missing');
  assert.equal(actions[0].missing_strategy, 'median');
  assert.deepEqual(actions[0].columns, ['age']);

  const payload = buildCleaningPayload(
    { remove_duplicates: false, missing_strategy: 'none', fill_value: '' },
    sampleRecommendations,
    decisions
  );
  assert.equal(payload.column_actions.length, 1);
});

test('formats human-readable operation descriptions', () => {
  assert.equal(
    describeProposedOperation(sampleRecommendations[0].proposed_operation),
    'Fill missing age using median'
  );
  assert.equal(
    describeProposedOperation(sampleRecommendations[1].proposed_operation),
    'Remove exact duplicate rows'
  );
  assert.equal(
    describeProposedOperation(sampleRecommendations[2].proposed_operation),
    'Manual review only (no automatic changes)'
  );
});
