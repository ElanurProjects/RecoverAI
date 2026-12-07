

\# Historical Recovery Scenarios



\## Purpose



This document translates publicly documented historical disaster

recovery challenges into technology-neutral design scenarios for

RecoverAI.



These scenarios are not a statement about Atlassian's current

infrastructure, security posture, or operational capabilities.



RecoverAI is an independent prototype. It is not connected to

Atlassian systems and does not access Atlassian production data.



\## Reference event



Atlassian published a post-incident review concerning its April 5,

2022 incident.



The review described an incorrect identifier list that resulted in

customer sites being deleted instead of only the intended application

instances.



The incident was not an AWS region outage.



Public reference:

https://www.atlassian.com/blog/how-we-build/post-incident-review-april-2022-outage



\## Scenario A — Incorrect resource scope



\### Situation



An operator or automated process submits a destructive operation

with an incorrectly scoped list of resource identifiers.



The intended target is a limited application-level resource, but the

submitted scope may include higher-level site resources.



\### RecoverAI design questions



\- Is the resource type explicit?

\- Is the target tenant validated?

\- Is the requested scope displayed before approval?

\- Can the operation be assessed without executing it?

\- Is a second approval required for high-impact operations?

\- Is a rollback or restoration plan documented?



\### Expected system behavior



RecoverAI should identify ambiguity and missing safeguards in a

proposed operation.



The assessment must not execute deletion, modify infrastructure,

or claim that a proposed operation is safe.



\## Scenario B — Multi-site recovery planning



\### Situation



Several sites require restoration planning after a shared incident.



Each site may contain multiple product instances and data domains.



\### RecoverAI design questions



\- Can sites be selected within one tenant?

\- Are product dependencies represented?

\- Are data-domain dependencies represented separately?

\- Are dependency cycles detected?

\- Are dependencies outside the selected scope reported?

\- Are missing RTO and RPO configurations visible?



\### Expected system behavior



RecoverAI produces a tenant-scoped planning result with separate

product and data-domain dependency orders.



The result is a planning artifact, not an executable recovery schedule.



\## Scenario C — Data and identity dependencies



\### Situation



A product may depend on identity, configuration, attachments,

media, application data, or external integrations.



Restoring the product without its required dependencies may result

in an incomplete service.



\### RecoverAI design questions



\- Are data domains associated with sites and product instances?

\- Can required and optional dependencies be distinguished?

\- Are external dependencies identified?

\- Are dependency cycles and downstream blocked nodes reported?

\- Is human validation required before recovery approval?



\### Expected system behavior



RecoverAI reports the modeled dependencies and structural blockers.

It does not verify the existence, integrity, or recoverability of

real customer data.



\## Scenario D — Recovery validation and governance



\### Situation



A proposed recovery plan needs technical review, business approval,

and incident coordination.



\### RecoverAI design questions



\- Are backup and replication evidence declarations captured?

\- Are capacity and rollback declarations captured?

\- Are approval states visible?

\- Are unverified declarations clearly distinguished from evidence?

\- Is the generated plan recorded in the audit log?



\### Expected system behavior



RecoverAI identifies missing declarations and approval states.

Submitted booleans are not independent proof of backup integrity,

replication health, capacity, or recovery success.



\## Scope limitations



The scenarios are based on public historical information and

synthetic design assumptions.



RecoverAI currently does not:



\- connect to Atlassian systems;

\- ingest Atlassian telemetry or customer data;

\- execute deletion, restoration, failover, or failback;

\- verify production backups or replication;

\- establish Atlassian's current RTO or RPO;

\- claim that Atlassian currently has the historical weaknesses.



Any real deployment would require authorization, discovery,

integration design, security review, and controlled validation.



