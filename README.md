
# RecoverAI

## AI-Supported Disaster Recovery, Risk Assessment & Resilience Management

RecoverAI is an engineering solution designed to support disaster recovery planning through incident management, risk assessment, service impact analysis, and recovery recommendations.

The project explores how structured risk analysis and service-level visibility can help organizations make more informed recovery decisions during critical incidents.

## Live Demo

[Open RecoverAI](https://recoverai-weld.vercel.app)

## Key Capabilities

- **Incident Management:** Create and monitor incidents with severity and affected-service information.
- **Risk Assessment:** Evaluate incident risk using a weighted risk-scoring approach.
- **Service Impact Analysis:** Identify services affected by an incident.
- **Recovery Recommendations:** Generate advisory recovery suggestions based on incident context.
- **Tenant Isolation:** Separate incident data by tenant.
- **Dashboard:** Monitor incidents, risk levels, and recovery-related information.

## Technology Stack

- **Backend:** Python, FastAPI
- **Frontend:** React, TypeScript, Vite
- **Database:** PostgreSQL
- **Deployment:** Vercel, Render
- **Database Hosting:** Aiven

## Architecture Overview

RecoverAI consists of three main components:

1. **Frontend:** An interactive dashboard for incident monitoring and risk visibility.
2. **Backend API:** Handles incident management, risk assessment, and recovery recommendation logic.
3. **Database:** Stores incident and application data.

## Example Scenario

A primary database outage can affect multiple dependent services. RecoverAI can represent the incident, assess its risk, identify affected services, and provide recovery recommendations to support operational decision-making.

## Project Scope & Limitations

RecoverAI is an engineering demonstrator and a foundation for a disaster recovery and risk management consulting solution.

Recovery recommendations are **advisory only**. The system does not automatically execute database restoration, failover, or infrastructure recovery operations.

## Future Development

- Multi-region recovery planning
- Dependency-aware service impact analysis
- Integration with monitoring and alerting systems
- Recovery workflow validation and testing
- Enhanced resilience metrics

## Repository

[GitHub – RecoverAI](https://github.com/ElanurProjects/RecoverAI)
