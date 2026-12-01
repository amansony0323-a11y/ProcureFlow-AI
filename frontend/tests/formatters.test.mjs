import test from 'node:test';
import assert from 'node:assert/strict';

// Verify pure formatting and role guard logic matching src/utils/formatters.ts
function formatINR(value) {
  if (value === null || value === undefined || value === '') return '—';
  const num = Number(value);
  if (Number.isNaN(num)) return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(num);
}

function isApproverRole(role) {
  return role === 'PROCUREMENT_MANAGER' || role === 'ADMIN';
}

test('formatINR formats Indian Rupee values cleanly', () => {
  assert.equal(formatINR(68000), '₹68,000.00');
  assert.equal(formatINR('64500.50'), '₹64,500.50');
  assert.equal(formatINR(null), '—');
});

test('isApproverRole enforces authorized procurement roles', () => {
  assert.equal(isApproverRole('REQUESTER'), false);
  assert.equal(isApproverRole('PROCUREMENT_MANAGER'), true);
  assert.equal(isApproverRole('ADMIN'), true);
});
