

\# Atlassian April 2022 Incident — Technical Reference



\## 1. Purpose



This document records the publicly documented Atlassian April 2022 incident as a historical engineering reference for the independent RecoverAI proposal.



RecoverAI is not connected to Atlassian infrastructure. This document does not claim that Atlassian currently has the weaknesses described in its 2022 post-incident review.



\## 2. Official incident facts



Primary source:

https://www.atlassian.com/blog/how-we-build/post-incident-review-april-2022-outage



\- Incident date: April 5, 2022 (UTC).

\- Affected customers: 775.

\- Affected sites: 883.

\- The deletion activity occurred between 07:38 and 08:01 UTC.

\- Some affected customers experienced an outage lasting up to 14 days.

\- All affected customer sites were progressively restored by April 18, 2022.

\- Atlassian stated that no customer lost more than five minutes of data.

\- Atlassian stated that the event was not a cyberattack.



\## 3. Technical cause



Atlassian was removing a legacy standalone Insight application from customer sites.



The deletion process received identifiers for entire cloud sites instead of identifiers for the intended application instances.



The deletion API accepted both site identifiers and application identifiers. It did not provide a sufficiently strong safeguard to distinguish the intended deletion target from an entire customer site.



The script review process checked the endpoint and its usage but did not validate that the supplied identifiers represented the intended application objects.



The result was the deletion of 883 customer sites.



\## 4. Recovery complexity



The post-incident review describes a distributed architecture in which customer site information was spread across multiple products, services, and data stores.



The restoration process involved work such as:



\- Recreating site records.

\- Restoring identity information, users, groups, and permissions.

\- Restoring product databases.

\- Restoring media and attachment associations.

\- Restoring data across dependent services.

\- Restoring third-party application data.

\- Reapplying configuration and feature flags.

\- Validating the restored site internally.

\- Obtaining customer validation.



The first restoration approach involved approximately 70 steps and substantial sequential dependencies.



The later approach reduced complexity and increased parallelism. Atlassian reported that the accelerated approach took approximately 12 hours per site.



These figures describe the historical incident response, not a RecoverAI performance claim.



\## 5. Architectural distinction



The incident was not described as an AWS region outage.



Atlassian's review separately discussed:

\- Infrastructure resilience across Availability Zones.

\- Backup restoration after data corruption or deletion.

\- Large-scale restoration across multiple customer sites and products.



The incident primarily exposed the complexity of large-scale, multi-site, multi-product restorability at that time.



\## 6. Historical follow-up



Atlassian's August 10, 2022 update:

https://www.atlassian.com/blog/company-news/pir-update-august2022



The update described progress in four areas:



1\. Soft-delete safeguards and stronger deletion controls.

2\. Large-scale, multi-site, multi-product disaster recovery.

3\. Incident management and coordination.

4\. Customer contact backups and incident communications.



The update also described planned recurring large-scale DR exercises.



These are historical statements from 2022. They must not be interpreted as evidence of Atlassian's current internal capabilities or gaps.



\## 7. Relevance to RecoverAI



The incident is a reference scenario for evaluating whether a recovery-planning system can reason about:



\- Large batches of affected customer environments.

\- Product and service dependency graphs.

\- Safe restoration ordering.

\- Parallelizable recovery work.

\- Recovery objectives and estimates.

\- Evidence-based validation.

\- Human approval and recovery governance.

\- Auditable restoration decisions.



RecoverAI currently provides planning and decision-support capabilities only. It does not execute site restoration, access Atlassian systems, or verify production recovery.



\## 8. Source



Atlassian, "Post-Incident Review on the Atlassian April 2022 outage", April 29, 2022.



https://www.atlassian.com/blog/how-we-build/post-incident-review-april-2022-outage



