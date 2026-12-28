// The upstream generic check intentionally permits a single template match.
// No field in a pickup ledger should contain curly-brace placeholder syntax.
export const singleFieldCheck = (csv) =>
  /\{[A-Za-z]\w*\}/.test(csv) ? 'Review ledger contains an unresolved field' : null;
