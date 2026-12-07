# Threat Model (STRIDE, MVP)

**Assets:** a person's vehicle location and parking history (Data of Special Sensitivity under PPL Amendment 13 [L2]); sign photos; device tokens; provider credentials; operator LPR data.
**Actors:** curious/abusive third party (stalker, ex-partner), other app users, malicious insider, compromised provider, network attacker, lost/stolen phone.

| # | Threat | STRIDE | Mitigation (implemented unless marked) | Test |
|---|---|---|---|---|
| T1 | Find someone's car by licence plate | I | No plate endpoint; plates never stored in plaintext; provider lookup requires own vehicle + consent + operator-issued token | `test_no_endpoint_accepts_a_licence_plate`, `test_provider_lookup_requires_consent_and_owner` |
| T2 | Read another user's sessions (IDOR) | I | Owner-scoped queries; identical 404 for "not yours" | `test_cross_user_access_is_indistinguishable_from_missing` |
| T3 | Overwrite another user's session by guessing UUID | T | Owner check on upsert | same |
| T4 | Token theft from server DB | S | Only SHA-256 of 256-bit tokens stored; revocation on account deletion | `test_account_deletion_…` |
| T5 | Token theft on device | S | Keychain, `AfterFirstUnlockThisDeviceOnly`; widget has no network/token | code review (iOS unverified) |
| T6 | Location leakage via logs / traces | I | JSON log redaction (coords, plates, keys); access log logs route template only; uvicorn access log disabled; OTel excludes queries | `test_logs_redact…`, `test_access_log_has_route_template_not_query` |
| T7 | Location leakage via validation errors | I | Error bodies strip input values | `test_validation_errors_do_not_echo_coordinates` |
| T8 | Lock-screen shoulder surfing | I | Widget hides floor/spot by default | manual |
| T9 | Brute force / scraping | D/I | Token-bucket rate limit (per token or IP) | `test_rate_limit_returns_429` |
| T10 | Replay / duplicate sync | T | Idempotency keys bound to owner + request hash | `test_idempotency_replay_and_conflict` |
| T11 | Malicious/compromised provider data | T | Providers are evidence with priors, not truth; user correction wins; synthetic flagged | fusion tests |
| T12 | Fake "exact" location claims | — (integrity) | Spot/floor rules; replay metric `unsupported_claims` (target 0) | replay suite |
| T13 | Admin dashboard exposure | I/E | Separate admin token; aggregates only; k≥5 suppression; CSP, no-frame headers; bind to 127.0.0.1 in compose | `test_admin_requires_token…` |
| T14 | Backup exposure | I | Restricted volume; retention 14 d; encryption-at-rest is platform responsibility (⚠️ verify at deploy) | — |
| T15 | Supply chain | T/E | Pinned major versions, CI lint/tests; ⚠️ add dependency scanning (Dependabot/pip-audit) before production | — |
| T16 | Stolen phone | I | iOS data protection classes on photos/state; deletion control in Settings | — |
| T17 | Rate limiter is per-process | D | ⚠️ Shared store needed for >1 instance (DEPLOYMENT.md) | — |

Residual risks are tracked in `KNOWN_LIMITATIONS.md`.
