# SwiftRight Rules

## Purpose
SwiftRight runs SwiftUI apps on Windows.
It is a runtime, not an app: app-scoped rules bind the apps built on it.

## Canonical sources
- Read `docs/architecture.md` for structure, then `docs/sr1-status.md` and `docs/coverage-table.md` for what is proven.
- Treat `github.com/Orthic-Labs/swiftright` (public, branch `master`) as origin.

## Commands
- Run `gate preflight .` on the Mac before a push.
- Dispatch `swift-host-tests` for host and runtime changes and `factory-pairs` for Mac-versus-Windows parity cases.

## Locked invariants
- Compile and test on GitHub-hosted runners by default: this is Adrian's standing CI request for this repository (29 December 2026), so no run waits for a new one.
- On the Mac and the Dell run only `gate preflight .` and work that needs a person, a signing identity or real hardware.
- Never add a self-hosted runner: the repository is public.

## Verification
- Start each run by explicit dispatch, one at a time per repository, and watch it with one observer (workspace `docs/rules/public-ci.md`).
- Prove a Windows change with a green dispatched run, never with a local build alone.
