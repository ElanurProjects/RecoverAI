

\# RecoverAI — Capability Mapping for Large-Scale Restoration



\## Purpose



Map the current RecoverAI prototype to the engineering requirements derived from the Atlassian April 2022 historical incident.



This is an internal engineering assessment of the prototype. It is not an assessment of Atlassian's current production systems.



\## Existing capabilities



| Requirement | Current RecoverAI capability | Status |

|---|---|---|

| R-03 Multi-site recovery planning | Tenant-scoped service and region inventory; recovery planning | Partial |

| R-04 Dependency mapping | Service dependency graph and regional topology analysis | Partial |

| R-05 Safe recovery ordering | Dependency-aware ordering and cycle detection | Implemented in planner |

| R-06 Parallel recovery planning | Dependency ordering exists; explicit parallel execution stages are not yet established | Gap |

| R-09 RTO/RPO management | Configured targets, target pressure, heuristic recovery-time estimates | Partial |

| R-10 Scenario simulation | Disaster simulation and scenario comparison | Partial |

| R-11 Human approval governance | Regional failover/failback evidence and approval review | Partial |

| R-14 Auditability | Recovery history, audit records, and report generation | Partial |

| R-08 Recovery validation | Plan validation and evidence-aware safety checks | Partial |



\## Important missing capabilities



\### A. Customer/site/product inventory model



The current prototype models tenants, services, dependencies, and regions.



It does not yet provide a complete site-level, multi-product restoration model.



Proposed additions:

\- Customer environment or site entity.

\- Product instance entity.

\- Data-domain inventory.

\- Site-to-product relationships.

\- Product-to-service and product-to-data dependencies.

\- Third-party integration dependencies.



\### B. Batch restoration orchestration model



The current recovery planner produces service-oriented recovery plans.



It does not yet produce a complete batch restoration workflow across many customer sites and products.



Proposed additions:

\- Batch incident scope.

\- Per-site recovery state.

\- Per-product recovery state.

\- Cross-site progress aggregation.

\- Safe concurrency groups.

\- Retry and idempotency metadata.

\- Explicit blocked and completed task states.



\### C. Destructive-operation protection



The current prototype does not intercept or protect real deletion APIs.



Proposed design-only additions:

\- Object-type validation.

\- Tenant and site scope validation.

\- Dry-run preview.

\- Explicit impact summary.

\- Approval policy.

\- Soft-delete workflow model.

\- Rollback-plan validation.



\### D. Evidence-backed restoration



Current validation can evaluate a recovery plan and accept evidence fields, but the prototype does not connect to a real backup or replication platform.



Required future integrations would need to establish:

\- Backup existence and integrity.

\- Restore-point availability.

\- Replication health.

\- Destination capacity.

\- Data consistency.

\- Post-restore service validation.



These checks must be based on trusted evidence, not manually assumed operational facts.



\### E. Large-scale recovery simulation



Current scenario simulation focuses on service and regional failure scenarios.



A separate batch-restoration simulator is needed to model:

\- Many affected sites.

\- Multiple products per site.

\- Shared data stores.

\- Cross-product dependencies.

\- Parallel recovery capacity.

\- Validation bottlenecks.

\- Recovery-time distributions.



\## Proposed implementation sequence



1\. Add site and product inventory entities.

2\. Add data-domain and cross-product dependency modeling.

3\. Add batch incident scope and batch recovery planning.

4\. Add safe parallel recovery stages.

5\. Add destructive-operation safety assessment.

6\. Add evidence-backed restoration validation interfaces.

7\. Add large-scale batch simulation.

8\. Add batch recovery progress and audit reporting.



\## Explicit limitations



RecoverAI is an independent prototype and proposal.



It currently:

\- Does not connect to Atlassian.

\- Does not access Atlassian customer or production data.

\- Does not ingest live infrastructure telemetry.

\- Does not execute deletion, restoration, failover, or failback.

\- Does not verify actual backup integrity or production recovery.

\- Does not demonstrate production-scale performance.



Any future integration or operational use would require authorization, security review, real system evidence, and controlled testing.



\## Reference sources



Atlassian, April 2022 Post-Incident Review:

https://www.atlassian.com/blog/how-we-build/post-incident-review-april-2022-outage



Atlassian, August 2022 progress update:

https://www.atlassian.com/blog/company-news/pir-update-august2022



