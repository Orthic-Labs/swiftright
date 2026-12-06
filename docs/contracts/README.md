# SwiftRight contracts: governance

Advisory reference, not a governing contract: SwiftRight is not an app (Adrian, 2026-10-29, relayed; `/Volumes/D/claude/decisions.md`, last entries). App-scoped rules (M22, per-product signing, parity table, RightKit app placement) bind apps built on SwiftRight, not SwiftRight itself. Nothing in this directory is committed until Adrian says so.

Contracts: runtime, host-painter, renderer, ime-tsf-candidate, accessibility, factory-pairs-ci, release-packaging, test-harness.

## Build approval rule (Adrian, 2026-10-29; effective now for every agent)

Source text: `/Volumes/D/scratch/lead-reviews/BUILD-APPROVAL-RULE.md` (relayed by the RightKit lead; not independently read from Adrian's transcript). Copied verbatim below.

# Build approval rule (Adrian, 2026-10-29) — text for every contract and the workspace rules

Adrian: "no agent is allowed to build more than once, ever build needs my approval. If a build fails (after class A), i need a full breakdown ... what failed, why it failed, was it avoidable, whose fault it was, why didn't it fail on class A. what was done to prevent another failure and my express approval for the next build."

## Rule
- A build is any gate stage that compiles or packages (compile, package, qualify, release, dev, test runs that compile). A Class A-only check is not a build.
- Every build needs Adrian's express approval for that build, quoted in the request (his words + time). One approval = one build. No agent retries, re-runs or re-submits a build without a new approval.
- If a build fails after Class A, the agent stops, writes the Build Failure Report below, and asks Adrian for approval of the next build. Nothing builds until he approves.

## Build Failure Report (mandatory format)
1. Build: repository, commit sha, stage, host, exact gate command, Adrian's approval (quote + time), start/end, wall-clock.
2. What failed: the failing unit/test/step and the error excerpt; raw log path + sha256.
3. Why it failed: root cause with evidence (file:line, log line), established by reproducing it, not guessed.
4. Avoidable: yes/no, and what would have avoided it.
5. Whose fault: the agent/chat, commit sha or decision that caused it; or the external tool/infrastructure, with evidence.
6. Why Class A did not catch it: which Class A check should have caught it, and the gap.
7. Prevention done: the contract rule, Class A check or test added (sha), and proof it now catches this failure.
8. Next build: exactly what will be built and why it will pass; "awaiting Adrian's express approval".

## How this applies in this repo
- A push to `master` triggers CI compiles (swiftright-ci, render-windows, factory-pairs). Treat a push that triggers a build as a build: ask Adrian for express approval first, quoting his words.
- Dell harness runs that only exercise an already-built binary are not builds; runs that compile or package are.
