# ADR-0013 — Retire the Vercel hosting plan

**Status** · Hosting on hold, 2026-12-23. Supersedes the hosting choice in [ADR-0011](0011-hosting-vercel-neon.md). Selection of a replacement is open.

## Context

SunVeda is removing its Vercel projects. The Health App had a hosting design and a local web client. On 2026-12-23 the SunVeda Technologies project list contained no Health App deployment. There is no Health App database transfer or AWS cutover to report.

## Decision

- Retire the proposed Vercel deployment, marketplace database integration and Blob configuration. Do not provision them from the historical notes.
- Continue local and CI testing with synthetic fixtures. Keep the approved [Next.js web client and backend for frontend](0008-web-client-stack.md), [server-side session boundary](0009-web-session-and-token-handling.md), PostgreSQL data model and private storage requirements.
- Keep identity and clinical upload adapters closed. A local walkthrough, passing CI or a deployed service for another product does not grant access to health records.

## What a replacement decision must cover

| Area | Evidence needed before launch |
|---|---|
| Hosting and location | Record the provider, compute region, database and replica locations, backup regions, edge processing, log destinations and subprocessors. Review all cross-border flows. |
| Isolation and keys | Separate test and production credentials and storage. Document least-privilege roles, master-key custody, rotation, application-level encryption and authenticated access to quarantined files. |
| Operations | Verify backups and restores, retention and deletion across replicas, access logs without record contents, incident response, abuse limits and costs. |
| Approval | Complete the [existing review gates](../architecture/hosting-and-compliance.md#6-gates-before-real-data) against the proposed provider. Record the owner, engineering and legal reviews before using any real data. |

AWS can be evaluated separately. Neither the previous Google Cloud design nor another SunVeda application's AWS region is an automatic replacement.
