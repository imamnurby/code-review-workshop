# Waitlist review guidelines

- Prioritise functional bugs and regressions that change who receives an offer or in what order.
- Use [the waitlist contract](../../../../docs/contract.md) as the source of expected behaviour.
- When a comparison changes, examine inputs just below, at, and just above its boundary.
- Preserve cancellation handling, stable ordering, and the existing domain types.
- Use the configured tools for lint and import ordering.
- Report actionable issues introduced by the reviewed change and keep mechanical diagnostics in the tool report.
