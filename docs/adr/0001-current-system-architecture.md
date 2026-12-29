# ADR-0001: RecoverAI Current System Architecture

- Status: Implemented architecture record
- Date: 2026-12-22

## Context

RecoverAI is an engineering solution for disaster recovery,
risk assessment, and resilience management.

## Current Architecture

- Frontend: React, TypeScript, and Vite.
- Backend: Python and FastAPI.
- Database: PostgreSQL.
- API: REST endpoints for health checks, incident management,
  risk assessment, and recovery recommendations.
- Deployment: Frontend on Vercel, backend on Render,
  and PostgreSQL on Aiven.

## Implemented Decisions

1. The frontend and backend are maintained as separate applications.
2. FastAPI provides the backend API.
3. PostgreSQL is used for persistent application data.
4. Incident queries use tenant identifiers to scope returned data.
5. Risk assessment produces a risk score and factor contributions.
6. Recovery recommendations are informational and are not
   automatically executed.

## Limitations

- Tenant-scoped queries do not, by themselves, establish
  complete authentication or authorization.
- Recovery recommendations do not perform automatic failover
  or execute recovery operations.
- The current risk and recommendation logic should not be
  represented as a validated predictive machine-learning model.

## Consequences

This architecture supports the current incident, risk assessment,
and recommendation workflows. Further security, automation,
and resilience validation would be required before treating
the system as an enterprise-ready production service.
