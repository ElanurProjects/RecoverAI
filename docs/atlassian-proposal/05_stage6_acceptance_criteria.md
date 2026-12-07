

\# Stage 6 — Acceptance Criteria



\## 1. Historical accuracy



\- \[ ] April 2022 incident is described as a historical event.

\- \[ ] The event is not incorrectly described as an AWS region outage.

\- \[ ] Historical facts are separated from design assumptions.

\- \[ ] No claim is made about Atlassian's current internal weaknesses.

\- \[ ] Public source links are included.



\## 2. Recovery inventory



\- \[ ] Sites are tenant-scoped.

\- \[ ] Product instances are tenant-scoped and associated with sites.

\- \[ ] Data domains are tenant-scoped and associated with sites.

\- \[ ] Product and data-domain dependencies are represented.

\- \[ ] Cross-tenant references are rejected by database constraints.



\## 3. Dependency planning



\- \[ ] Product dependency ordering is generated.

\- \[ ] Data-domain dependency ordering is generated separately.

\- \[ ] Product dependency cycles are detected.

\- \[ ] Data-domain dependency cycles are detected.

\- \[ ] Nodes blocked downstream of cycles are identified.

\- \[ ] External required dependencies are reported.

\- \[ ] Optional dependencies do not block mandatory ordering.

\- \[ ] The response clearly states that separate orders are not a

&#x20;     unified executable schedule.



\## 4. Objectives and governance



\- \[ ] Missing RTO and RPO configuration is reported.

\- \[ ] Evidence declarations are distinguished from verified evidence.

\- \[ ] Human approval states are visible.

\- \[ ] Structural blockers prevent human-review eligibility.

\- \[ ] The system never sets execution\_authorized to true.

\- \[ ] The system does not execute recovery operations.



\## 5. Auditability



\- \[ ] Batch recovery plan generation creates an audit record.

\- \[ ] The audit record is tenant-scoped.

\- \[ ] Product and data-domain dependency findings are recorded.

\- \[ ] Cycle and blocked-node identifiers are recorded.

\- \[ ] Governance status and execution limitations are recorded.



\## 6. Product boundaries



\- \[ ] No Atlassian production connection is claimed.

\- \[ ] No live telemetry ingestion is claimed.

\- \[ ] No real backup or replication verification is claimed.

\- \[ ] No infrastructure modification is performed.

\- \[ ] No production recovery success is claimed.



\## 7. Final validation



The final validation phase must verify:



\- API schema and route consistency;

\- database migration consistency;

\- tenant isolation;

\- dependency graph correctness;

\- audit record creation;

\- frontend compatibility;

\- security and authorization boundaries;

\- performance under representative synthetic workloads.



Passing these checks would validate the tested prototype scope only.

It would not establish production readiness for Atlassian or any

other organization.



