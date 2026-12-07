

\# RecoverAI — Large-Scale Restoration Requirements



\## Purpose



Translate the publicly documented Atlassian April 2022 incident into technology-neutral engineering requirements.



These requirements are a proposal derived from a historical event. They are not claims about Atlassian's current architecture.



\## Requirements



| ID | Requirement | Expected capability | Priority |

|---|---|---|---|

| R-01 | Destructive-operation safeguards | Validate object type, scope, tenant, and target before destructive actions | Critical |

| R-02 | Staged deletion and rollback | Support soft deletion, delayed execution, approval, and rollback planning | Critical |

| R-03 | Multi-site recovery planning | Model a large set of affected customer environments in one recovery event | Critical |

| R-04 | Multi-product dependency mapping | Represent dependencies between products, services, identity, data, and integrations | Critical |

| R-05 | Dependency-safe restoration | Generate a valid recovery order and detect cycles or blocked dependencies | Critical |

| R-06 | Parallel recovery planning | Identify independent recovery tasks that can be executed concurrently | High |

| R-07 | Data restoration integrity | Track backup, replication, consistency, and restoration evidence | Critical |

| R-08 | Recovery validation | Validate restored records, permissions, product availability, and customer acceptance | Critical |

| R-09 | RTO/RPO management | Estimate recovery duration and compare it with configured recovery objectives | High |

| R-10 | Large-scale simulation | Simulate batch incidents and compare alternative recovery strategies | High |

| R-11 | Human approval governance | Require explicit approvals and evidence before operational decisions | Critical |

| R-12 | Incident coordination | Track workstreams, blockers, ownership, and recovery progress | High |

| R-13 | Communication continuity | Preserve access to critical contacts and communication channels during an incident | High |

| R-14 | Auditability | Preserve decisions, evidence, plan versions, and validation results | Critical |



\## Design constraints



1\. A recovery plan is not proof that recovery has occurred.

2\. A configured backup is not proof that the backup is restorable.

3\. A configured replication mode is not proof that replication is healthy.

4\. A target region marked active is not proof that it has sufficient capacity.

5\. A dependency graph is not proof of actual runtime dependency behavior.

6\. Parallel execution must not violate data or service dependencies.

7\. Destructive actions must remain outside RecoverAI's authority unless a separately authorized execution system is designed and approved.

8\. All operational approvals must be attributable and auditable.



\## Proposed acceptance criteria



\- Invalid target identifiers are rejected before a destructive workflow is approved.

\- A batch recovery plan identifies every affected environment and its associated products.

\- Dependency cycles and blocked tasks are explicitly reported.

\- Independent tasks are grouped into safe parallel execution stages.

\- Recovery estimates disclose assumptions and uncertainty.

\- Missing backup, replication, capacity, and validation evidence is visible.

\- The plan cannot be interpreted as authorization to execute recovery.

\- Each decision and approval is recorded in an audit trail.



\## Source



Atlassian, April 2022 Post-Incident Review:

https://www.atlassian.com/blog/how-we-build/post-incident-review-april-2022-outage



Atlassian, August 2022 progress update:

https://www.atlassian.com/blog/company-news/pir-update-august2022



