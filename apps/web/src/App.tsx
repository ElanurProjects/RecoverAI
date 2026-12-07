
import { useEffect, useMemo, useState } from "react";
import type { CSSProperties, FormEvent } from "react";
import { apiRequest } from "./api";
import RecoveryPlan from "./RecoveryPlan";
import ServiceDependencyDashboard from "./ServiceDependencyDashboard";
import DisasterSimulation from "./DisasterSimulation";
import ResilienceDashboard from "./ResilienceDashboard";
import AuditLogs from "./AuditLogs";
import RegionalArchitectureDashboard from "./RegionalArchitectureDashboard";
import RegionalRecoveryGovernance from "./RegionalRecoveryGovernance";
import "./App.css";

type Incident = {
  id: string;
  tenant_id: string;
  title: string;
  description: string;
  severity: string;
  status: string;
  affected_services: string[];
  rto_minutes: number;
  rpo_minutes: number;
  created_at: string;
};

type Risk = {
  risk_score: number;
  risk_level: string;
  factor_scores: Record<string, number | null>;
  weighted_contributions: Record<string, number>;
  regional_exposure_diagnostics?: {
    unavailable_reason?: string;
    matched_affected_service_count?: number;
    services_with_region_record_count?: number;
    services_without_region_count?: number;
    services_with_missing_region_record_count?: number;
    services_with_assessable_region_count?: number;
  } | null;
};

type Recommendation = {
  action: string;
  priority: string;
  description?: string;
};

type Recovery = {
  recommendations: Recommendation[];
  recommendation_count: number;
  execution_mode: string;
  regional_priority_summary?: {
    assessment_count?: number;
    average_region_priority_score?: number | null;
    highest_region_priority_score?: number | null;
  } | null;
};

type RecoveryApiResponse = {
  recommendations?: unknown;
  recommendation_count?: number;
  execution_mode?: string;
  recovery_plan?: unknown;
  recovery_steps?: unknown;
  regional_priority_summary?: Recovery["regional_priority_summary"];
};

function normalizeRecoveryResponse(payload: RecoveryApiResponse): Recovery {
  const plan = payload.recovery_plan;
  const planObject =
    plan && typeof plan === "object" && !Array.isArray(plan)
      ? (plan as Record<string, unknown>)
      : {};

  const candidates = [
    payload.recommendations,
    planObject.recommendations,
    planObject.steps,
    planObject.recovery_steps,
    payload.recovery_steps,
    Array.isArray(plan) ? plan : undefined,
  ];

  const rawItems =
    candidates.find((value) => Array.isArray(value)) as unknown[] | undefined;

  const recommendations: Recommendation[] = (rawItems ?? [])
    .filter(
      (item): item is Record<string, unknown> =>
        item !== null && typeof item === "object"
    )
    .map((item, index) => ({
      action: String(
        item.action ?? item.name ?? item.service ?? `Recovery step ${index + 1}`
      ),
      priority: String(item.priority ?? item.priority_score ?? index + 1),
      description:
        typeof item.description === "string"
          ? item.description
          : typeof item.reason === "string"
            ? item.reason
            : typeof item.service === "string"
              ? `Affected service: ${item.service}`
              : undefined,
    }));

  return {
    recommendations,
    recommendation_count:
      payload.recommendation_count ?? length,
    execution_mode: payload.execution_mode ?? "Recommendation only",
    regional_priority_summary: payload.regional_priority_summary ?? null,
  };
}

type IncidentDetails = {
  incident: Incident;
  risk: Risk;
  recovery: Recovery;
};

type NewIncident = {
  title: string;
  description: string;
  severity: string;
  affected_services: string;
  rto_minutes: number;
  rpo_minutes: number;
};

const STATUS_FDÜŞÜK: Record<string, string> = {
  detected: "investigating",
  investigating: "recovery_in_progress",
  recovery_in_progress: "resolved",
};

const STATUS_LABELS: Record<string, string> = {
  detected: "Detected",
  investigating: "Investigating",
  recovery_in_progress: "Recovery in progress",
  resolved: "Resolved",
};

const STATUS_STEPS = [
  "detected",
  "investigating",
  "recovery_in_progress",
  "resolved",
];

const SEVERITY_LABELS: Record<string, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

const VALID_SEVERITIES = ["low", "medium", "high", "critical"];

const menuItems = [
  "Overview",
  "Incidents",
  "Risk Intelligence",
  "Recovery Plans",
  "Service Inventory",
  "Disaster Simulation",
  "Resilience Assessment",
  "Regional Architecture",
  "Regional Recovery Governance",
  "Audit & Security",
];

const PAGE_LABELS: Record<string, string> = {
  "Overview": "Overview",
  "Incidents": "Incidents",
  "Risk Intelligence": "Risk Intelligence",
  "Recovery Plans": "Recovery Plans",
  "Service Inventory": "Service Inventory",
  "Disaster Simulation": "Disaster Simulation",
  "Resilience Assessment": "Resilience Assessment",
  "Regional Architecture": "Regional Architecture",
  "Regional Recovery Governance": "Regional Recovery Governance",
  "Audit & Security": "Audit & Security",
};

function formatPageLabel(page: string) {
  return PAGE_LABELS[page] ?? page;
}

function formatExecutionMode(mode?: string | null) {
  if (!mode) return "No incident selected";
  const labels: Record<string, string> = {
    recommendation_only: "Recommendation only",
  };
  return labels[mode] ?? mode;
}



const menuIcons = ["⌂", "▤", "⌕", "↻", "▦", "⚡", "◇", "◎"];

const fieldStyle: CSSProperties = {
  width: "100%",
  padding: "11px 12px",
  borderRadius: "7px",
  border: "1px solid #34435d",
  background: "#0b1425",
  color: "#edf1fa",
  fontSize: "13px",
  marginTop: "7px",
};

const labelStyle: CSSProperties = {
  display: "block",
  color: "#aab7cb",
  fontSize: "12px",
  marginBottom: "15px",
};

const primaryButtonStyle: CSSProperties = {
  background: "#4778f5",
  color: "white",
  border: "none",
  borderRadius: "7px",
  padding: "11px 17px",
  cursor: "pointer",
  fontWeight: 700,
};

const secondaryButtonStyle: CSSProperties = {
  background: "#1a2942",
  color: "#c7d3eb",
  border: "1px solid #344766",
  borderRadius: "7px",
  padding: "10px 14px",
  cursor: "pointer",
  fontWeight: 600,
};

function formatStatus(status: string) {
  return STATUS_LABELS[status] ?? status.replaceAll("_", " ");
}

function formatSeverity(severity: string) {
  return SEVERITY_LABELS[severity] ?? severity;
}


function formatIncidentTitle(title: string) {
  const labels: Record<string, string> = {
    "Primary Database Failure": "Primary Database Failure",
  };
  return labels[title] ?? title;
}

function formatIncidentDescription(description: string) {
  const labels: Record<string, string> = {
    "Primary PostgreSQL database becomes unavailable":
      "The primary PostgreSQL database becomes unavailable.",
  };
  return labels[description] ?? description;
}

function formatServiceName(service: string) {
  const labels: Record<string, string> = {
    "customer-api": "Customer API",
    "payment-service": "Payment Service",
    postgresql: "PostgreSQL",
  };
  return labels[service] ?? service;
}

function formatPriority(priority: string) {
  const labels: Record<string, string> = {
    critical: "CRITICAL",
    high: "HIGH",
    medium: "MEDIUM",
    low: "DÜŞÜK",
  };
  return labels[priority.toLowerCase()] ?? priority;
}
function formatNumber(value: number, maximumFractionDigits = 2) {
  return new Intl.NumberFormat("en-GB", {
    maximumFractionDigits,
  }).format(value);
}

function formatFactorLabel(key: string) {
  const labels: Record<string, string> = {
    severity: "Incident severity",
    service_impact: "Service impact",
    service_criticality: "Service criticality",
    rto_pressure: "RTO pressure",
    rpo_pressure: "RPO pressure",
    regional_exposure: "Regional exposure",
  };

  return labels[key] ?? key.replaceAll("_", " ");
}

function formatRegionalExposureReason(reason?: string) {
  const reasons: Record<string, string> = {
    no_matching_affected_services:
      "Affected services envanterde eşleştirilemedi.",
    service_region_not_assigned:
      "Eşleşen hizmetlere henüz bir bölge atanmamış.",
    region_record_not_found:
      "Hizmetin atanmış bölge kaydı bulunamadı.",
    region_configuration_incomplete:
      "Bölgenin durum veya kurtarma modu bilgisi eksik ya da tanınmıyor.",
    partial_coverage:
      "Bazı etkilenen hizmetler için bölge bilgisi mevcut değil.",
    available: "Regional exposure bilgisi mevcut.",
  };

  return reasons[reason ?? ""] ??
    "Regional exposure hesaplanamad?; b?lge envanterini kontrol edin.";
}

function formatDate(date: string) {
  const parsed = new Date(date);

  if (Number.isNaN(parsed.getTime())) {
    return "Bilinmeyen tarih";
  }

  return parsed.toLocaleString("en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function parseAffectedServices(value: string): string[] {
  const services = value
    .split(",")
    .map((service) => service.trim())
    .filter(Boolean);

  const uniqueServices = new Map<string, string>();

  for (const service of services) {
    const normalized = service.toLowerCase();

    if (!uniqueServices.has(normalized)) {
      uniqueServices.set(normalized, service);
    }
  }

  return Array.from(uniqueServices.values());
}

function App() {
  const [activePage, setActivePage] = useState("Overview");
  const [data, setData] = useState<IncidentDetails[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formMessage, setFormMessage] = useState("");
  const [formError, setFormError] = useState("");
  const [actionFeedback, setActionFeedback] = useState("");

  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(
    null
  );
  const [updatingStatus, setUpdatingStatus] = useState(false);

  const [searchText, setSearchText] = useState("");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");

  const [newIncident, setNewIncident] = useState<NewIncident>({
    title: "",
    description: "",
    severity: "high",
    affected_services: "",
    rto_minutes: 60,
    rpo_minutes: 15,
  });

  async function loadDashboard(showRefreshState = false) {
    try {
      if (showRefreshState) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }

      setError("");

      const incidents = await apiRequest<Incident[]>("/incidents");

      const details = await Promise.all(
        incidents.map(async (incident) => {
          const [risk, recovery] = await Promise.all([
            apiRequest<Risk>(`/incidents/${incident.id}/risk`),
            apiRequest<RecoveryApiResponse>(`/incidents/${incident.id}/recovery`).then(normalizeRecoveryResponse),
          ]);

          return { incident, risk, recovery };
        })
      );

      setData(details);

      setSelectedIncidentId((previous) => {
        if (
          previous &&
          details.some((item) => item.incident.id === previous)
        ) {
          return previous;
        }

        return details[0]?.incident.id ?? null;
      });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load incident data."
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  async function createIncident(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (saving) return;

    try {
      setSaving(true);
      setFormMessage("");
      setFormError("");
      setActionFeedback("");
      setError("");

      const title = newIncident.title.trim();
      const description = newIncident.description.trim();
      const affectedServices = parseAffectedServices(
        newIncident.affected_services
      );

      const rto = newIncident.rto_minutes;
      const rpo = newIncident.rpo_minutes;

      if (!title) {
        throw new Error("Incident title cannot be empty.");
      }

      if (title.length > 200) {
        throw new Error("Incident title cannot exceed 200 characters.");
      }

      if (!description) {
        throw new Error("Incident description cannot be empty.");
      }

      if (description.length > 2000) {
        throw new Error("Description cannot exceed 2000 characters.");
      }

      if (!VALID_SEVERITIES.includes(newIncident.severity)) {
        throw new Error("Select a valid incident severity.");
      }

      if (affectedServices.length === 0) {
        throw new Error("Enter at least one affected service.");
      }

      if (newIncident.affected_services.length > 1000) {
        throw new Error("Affected services input is too long.");
      }

      if (
        !Number.isSafeInteger(rto) ||
        !Number.isFinite(rto) ||
        rto < 1
      ) {
        throw new Error("RTO must be a positive whole number of minutes.");
      }

      if (
        !Number.isSafeInteger(rpo) ||
        !Number.isFinite(rpo) ||
        rpo < 0
      ) {
        throw new Error("RPO must be a non-negative whole number of minutes.");
      }

      const payload = {
        title,
        description,
        severity: newIncident.severity,
        affected_services: affectedServices,
        rto_minutes: rto,
        rpo_minutes: rpo,
      };

      const createdIncident = await apiRequest<Incident>("/incidents", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      setSelectedIncidentId(createdIncident.id);

      setNewIncident({
        title: "",
        description: "",
        severity: "high",
        affected_services: "",
        rto_minutes: 60,
        rpo_minutes: 15,
      });

      setShowCreateForm(false);
      setFormMessage("");
      setActionFeedback("Incident created successfully.");

      await loadDashboard(true);
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Incident creation failed."
      );
    } finally {
      setSaving(false);
    }
  }

  async function advanceIncidentStatus(incident: Incident) {
    const nextStatus = STATUS_FDÜŞÜK[incident.status];

    if (!nextStatus || updatingStatus) return;

    try {
      setUpdatingStatus(true);
      setError("");
      setActionFeedback("");

      await apiRequest<Incident>(`/incidents/${incident.id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });

      setActionFeedback(
        `Incident status updated to ${formatStatus(nextStatus)}.`
      );

      await loadDashboard(true);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Status update failed."
      );
    } finally {
      setUpdatingStatus(false);
    }
  }

  const selectedIncident = data.find(
    (item) => item.incident.id === selectedIncidentId
  );

  const filteredIncidents = useMemo(() => {
    const query = searchText.trim().toLowerCase();

    return data.filter(({ incident }) => {
      const matchesSearch =
        !query ||
        incident.title.toLowerCase().includes(query) ||
        incident.description.toLowerCase().includes(query) ||
        incident.affected_services.some((service) =>
          service.toLowerCase().includes(query)
        );

      const matchesSeverity =
        severityFilter === "all" || incident.severity === severityFilter;

      const matchesStatus =
        statusFilter === "all" || incident.status === statusFilter;

      return matchesSearch && matchesSeverity && matchesStatus;
    });
  }, [data, searchText, severityFilter, statusFilter]);

  const totalIncidents = data.length;

  const criticalIncidents = data.filter(
    (item) => item.incident.severity === "critical"
  ).length;

  const openIncidents = data.filter(
    (item) => item.incident.status !== "resolved"
  ).length;

  const resolvedIncidents = data.filter(
    (item) => item.incident.status === "resolved"
  ).length;

  const highRiskOpenIncidents = data.filter(
    (item) =>
      item.incident.status !== "resolved" &&
      item.risk.risk_score >= 60
  ).length;

  const maximumRisk = data.length
    ? Math.max(...data.map((item) => item.risk.risk_score))
    : 0;

  const recommendations =
    selectedIncident?.recovery.recommendations ?? [];

  const factorLabels: Record<string, string> = {
    severity: "Incident severity",
    service_impact: "Service impact",
    service_criticality: "Service criticality",
    rto_pressure: "RTO pressure",
    rpo_pressure: "RPO pressure",
    regional_exposure: "Regional exposure",
  };

  function renderModule() {
    switch (activePage) {
      case "Recovery Plans":
        return <RecoveryPlan />;
      case "Service Inventory":
        return <ServiceDependencyDashboard />;
      case "Disaster Simulation":
        return <DisasterSimulation />;
      case "Resilience Assessment":
        return <ResilienceDashboard />;
      case "Regional Architecture":
        return <RegionalArchitectureDashboard />;
      case "Regional Recovery Governance":
        return <RegionalRecoveryGovernance />;
      case "Audit & Security":
        return <AuditLogs />;
      default:
        return null;
    }
  }

  const isIncidentPage = [
    "Overview",
    "Incidents",
    "Risk Intelligence",
  ].includes(activePage);

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">R</div>
          <div>
            <h2>RecoverAI</h2>
            <span>DISASTER INTELLIGENCE</span>
          </div>
        </div>

        <p className="menu-label">WORKSPACE</p>

        <nav aria-label="Main navigation">
          {menuItems.map((item, index) => (
            <button
              key={item}
              type="button"
              className={
                activePage === item ? "menu-item active" : "menu-item"
              }
              aria-current={activePage === item ? "page" : undefined}
              onClick={() => {
                setActivePage(item);
                setShowCreateForm(false);
                setFormMessage("");
                setFormError("");
                setActionFeedback("");
              }}
            >
              <span className="menu-icon" aria-hidden="true">
                {menuIcons[index]}
              </span>
              <span>{formatPageLabel(item)}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="system-status">
            <span className="status-dot"></span>
            <div>
              <strong>Authentication Verified</strong>
              <small>Secure API Session</small>
            </div>
          </div>
          <p>RECOVERAI · VERSION 0.8.0</p>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <span className="breadcrumb">Workspace / </span>
            <strong>{formatPageLabel(activePage)}</strong>
          </div>
          <div className="topbar-right">
            <span className="environment">DEVELOPMENT</span>
            <div className="avatar" aria-label="RecoverAI workspace">
              RA
            </div>
          </div>
        </header>

        <section className="dashboard">
          <div className="page-heading">
            <div>
              <p className="eyebrow">ENGINEERING & CONSULTING INITIATIVE</p>
              <h1>{formatPageLabel(activePage)}</h1>
              <p className="subtitle">
                Assess infrastructure risks, improve resilience, and design tailored disaster recovery strategies.
              </p>
            </div>

            {isIncidentPage && (
              <div
                style={{
                  display: "flex",
                  gap: "10px",
                  flexWrap: "wrap",
                }}
              >
                <button
                  type="button"
                  style={secondaryButtonStyle}
                  disabled={loading || refreshing}
                  onClick={() => void loadDashboard(true)}
                >
                  {refreshing ? "Refreshing..." : "Refresh"}
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setShowCreateForm(!showCreateForm);
                    setFormMessage("");
                    setFormError("");
                    setActionFeedback("");
                  }}
                  style={primaryButtonStyle}
                  disabled={saving}
                >
                  {showCreateForm ? "Close form" : "+ Create Incident"}
                </button>
              </div>
            )}
          </div>

          {isIncidentPage && actionFeedback && (
            <div className="success-message" role="status" aria-live="polite">
              {actionFeedback}
            </div>
          )}

          {isIncidentPage && showCreateForm && (
            <section
              className="panel"
              style={{ marginBottom: "22px", maxWidth: "850px" }}
            >
              <div className="panel-heading">
                <div>
                  <h2>Create New Incident</h2>
                  <p>Register an incident in the current tenant workspace.</p>
                </div>
                <span className="count-badge">NEW EVENT</span>
              </div>

              <form onSubmit={createIncident}>
                <label style={labelStyle}>
                  Incident title
                  <input
                    style={fieldStyle}
                    required
                    maxLength={200}
                    value={newIncident.title}
                    placeholder="e.g. Database replication failure"
                    onChange={(event) =>
                      setNewIncident({
                        ...newIncident,
                        title: event.target.value,
                      })
                    }
                  />
                </label>

                <label style={labelStyle}>
                  Description
                  <textarea
                    style={{
                      ...fieldStyle,
                      minHeight: "85px",
                      resize: "vertical",
                    }}
                    required
                    maxLength={2000}
                    value={newIncident.description}
                    placeholder="Describe the incident and its potential impact..."
                    onChange={(event) =>
                      setNewIncident({
                        ...newIncident,
                        description: event.target.value,
                      })
                    }
                  />
                </label>

                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
                    gap: "15px",
                  }}
                >
                  <label style={labelStyle}>
                    Severity
                    <select
                      style={fieldStyle}
                      value={newIncident.severity}
                      onChange={(event) =>
                        setNewIncident({
                          ...newIncident,
                          severity: event.target.value,
                        })
                      }
                    >
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High</option>
                      <option value="critical">Critical</option>
                    </select>
                  </label>

                  <label style={labelStyle}>
                    RTO target (minutes)
                    <input
                      style={fieldStyle}
                      type="number"
                      min="1"
                      step="1"
                      required
                      value={
                        Number.isFinite(newIncident.rto_minutes)
                          ? newIncident.rto_minutes
                          : ""
                      }
                      onChange={(event) =>
                        setNewIncident({
                          ...newIncident,
                          rto_minutes: event.target.valueAsNumber,
                        })
                      }
                    />
                    <small style={{ color: "#8493aa" }}>
                      Must be a positive whole number.
                    </small>
                  </label>

                  <label style={labelStyle}>
                    RPO target (minutes)
                    <input
                      style={fieldStyle}
                      type="number"
                      min="0"
                      step="1"
                      required
                      value={
                        Number.isFinite(newIncident.rpo_minutes)
                          ? newIncident.rpo_minutes
                          : ""
                      }
                      onChange={(event) =>
                        setNewIncident({
                          ...newIncident,
                          rpo_minutes: event.target.valueAsNumber,
                        })
                      }
                    />
                    <small style={{ color: "#8493aa" }}>
                      Zero is allowed; fractions are not.
                    </small>
                  </label>
                </div>

                <label style={labelStyle}>
                  Affected services
                  <input
                    style={fieldStyle}
                    required
                    maxLength={1000}
                    value={newIncident.affected_services}
                    placeholder="postgresql, customer-api, payment-service"
                    onChange={(event) =>
                      setNewIncident({
                        ...newIncident,
                        affected_services: event.target.value,
                      })
                    }
                  />
                  <small style={{ color: "#8493aa" }}>
                    Separate service names with commas. Duplicate names are
                    removed automatically.
                  </small>
                </label>

                <div
                  style={{
                    display: "flex",
                    gap: "10px",
                    alignItems: "center",
                    flexWrap: "wrap",
                  }}
                >
                  <button
                    type="submit"
                    disabled={saving}
                    style={{
                      ...primaryButtonStyle,
                      cursor: saving ? "wait" : "pointer",
                      opacity: saving ? 0.7 : 1,
                    }}
                  >
                    {saving ? "Saving..." : "Save Incident"}
                  </button>

                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => {
                      setShowCreateForm(false);
                      setFormError("");
                    }}
                    style={secondaryButtonStyle}
                  >
                    Cancel
                  </button>
                </div>

                {formError && (
                  <div className="error-message" role="alert">
                    {formError}
                  </div>
                )}

                {formMessage && (
                  <div className="success-message" role="status">
                    {formMessage}
                  </div>
                )}
              </form>
            </section>
          )}

          {!isIncidentPage && renderModule()}

          {isIncidentPage && loading && (
            <div className="empty-state" role="status" aria-live="polite">
              <strong>Loading incident workspace</strong>
              <p>Incidents, risk analizleri ve kurtarma önerileri yükleniyor.</p>
            </div>
          )}

          {isIncidentPage && error && (
            <div className="error-message" role="alert">
              <strong>Unable to retrieve incident data.</strong>
              <p>{error}</p>
              <button
                type="button"
                className="secondary"
                onClick={() => void loadDashboard()}
              >
                Retry
              </button>
            </div>
          )}

          {isIncidentPage && !loading && !error && (
            <>
              <div className="metric-grid">
                <div className="metric-card">
                  <span className="metric-label">TOTAL INCIDENTS</span>
                  <strong>{totalIncidents}</strong>
                  <span className="metric-note">Current workspace records</span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">OPEN INCIDENTS</span>
                  <strong>{openIncidents}</strong>
                  <span className="metric-note">Not yet resolved</span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">HIGH-RISK OPEN INCIDENTS</span>
                  <strong className="red">{highRiskOpenIncidents}</strong>
                  <span className="metric-note">Risk score of 60 or higher</span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">RESOLVED INCIDENTS</span>
                  <strong>{resolvedIncidents}</strong>
                  <span className="metric-note">Marked as resolved</span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">CRITICAL INCIDENTS</span>
                  <strong className="red">{criticalIncidents}</strong>
                  <span className="metric-note">Severity: critical</span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">HIGHEST RISK SCORE</span>
                  <strong>
                    {maximumRisk}
                    <span className="score-unit">/100</span>
                  </strong>
                  <span className="metric-note">
                    Prototype risk engine result
                  </span>
                </div>
              </div>

              <section className="panel incident-panel">
                <div className="panel-heading">
                  <div>
                    <h2>
                      {activePage === "Risk Intelligence"
                        ? "Incident Risk Analysis"
                        : activePage === "Incidents"
                          ? "Incident Record"
                          : "Recent Incidents"}
                    </h2>
                    <p>
                      Select a record to review its risk factors and recovery recommendations.

                    </p>
                  </div>
                  <span className="count-badge">
                    {filteredIncidents.length} / {totalIncidents} RECORD
                  </span>
                </div>

                <div
                  style={{
                    display: "flex",
                    gap: "10px",
                    flexWrap: "wrap",
                    marginBottom: "18px",
                  }}
                >
                  <input
                    style={{
                      flex: "1 1 230px",
                      maxWidth: "420px",
                    }}
                    aria-label="Search incidents"
                    placeholder="Search title, description or affected service..."
                    value={searchText}
                    onChange={(event) => setSearchText(event.target.value)}
                  />

                  <select
                    style={{ flex: "0 1 170px" }}
                    aria-label="Filter by severity"
                    value={severityFilter}
                    onChange={(event) => setSeverityFilter(event.target.value)}
                  >
                    <option value="all">All severities</option>
                    <option value="critical">Critical</option>
                    <option value="high">High</option>
                    <option value="medium">Medium</option>
                    <option value="low">Low</option>
                  </select>

                  <select
                    style={{ flex: "0 1 200px" }}
                    aria-label="Filter by incident status"
                    value={statusFilter}
                    onChange={(event) => setStatusFilter(event.target.value)}
                  >
                    <option value="all">All statuses</option>
                    <option value="detected">Detected</option>
                    <option value="investigating">Investigating</option>
                    <option value="recovery_in_progress">
                      Recovery in progress
                    </option>
                    <option value="resolved">Resolved</option>
                  </select>

                  <button
                    type="button"
                    className="secondary"
                    onClick={() => {
                      setSearchText("");
                      setSeverityFilter("all");
                      setStatusFilter("all");
                    }}
                  >
                    Clear filters
                  </button>
                </div>

                {filteredIncidents.length === 0 ? (
                  <div className="empty-state">
                    <strong>
                      {data.length === 0
                        ? "No incidents registered"
                        : "No matching incidents"}
                    </strong>
                    <p>
                      {data.length === 0
                        ? "Create an incident to begin reviewing risk and recovery "
                        : "Try changing the search term or filters."}
                    </p>
                    {data.length > 0 && (
                      <button
                        type="button"
                        className="secondary"
                        onClick={() => {
                          setSearchText("");
                          setSeverityFilter("all");
                          setStatusFilter("all");
                        }}
                      >
                        Reset filters
                      </button>
                    )}
                  </div>
                ) : (
                  <div className="table-wrapper">
                    <table>
                      <thead>
                        <tr>
                          <th>INCIDENT</th>
                          <th>SEVERITY</th>
                          <th>STATUS</th>
                          <th>RISK SCORE</th>
                          <th>CREATED</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredIncidents.map((item) => (
                          <tr
                            key={item.incident.id}
                            role="button"
                            aria-label={`View incident ${formatIncidentTitle(item.incident.title)}`}
                            aria-selected={
                              selectedIncidentId === item.incident.id
                            }
                            onClick={() =>
                              setSelectedIncidentId(item.incident.id)
                            }
                            onKeyDown={(event) => {
                              if (
                                event.key === "Enter" ||
                                event.key === " "
                              ) {
                                event.preventDefault();
                                setSelectedIncidentId(item.incident.id);
                              }
                            }}
                            tabIndex={0}
                            title="Olay ayrıntılarını görüntüle"
                            style={{
                              cursor: "pointer",
                              background:
                                selectedIncidentId === item.incident.id
                                  ? "#1c2b45"
                                  : "transparent",
                            }}
                          >
                            <td>
                              <strong>{formatIncidentTitle(item.incident.title)}</strong>
                              <small>
                                {item.incident.affected_services.map(formatServiceName).join(", ")}
                              </small>
                            </td>
                            <td>
                              <span className="severity">
                                {formatSeverity(
                                  item.incident.severity
                                ).toUpperCase()}
                              </span>
                            </td>
                            <td>
                              <span
                                className={`status-badge ${item.incident.status}`}
                              >
                                {formatStatus(item.incident.status)}
                              </span>
                            </td>
                            <td className="risk-value">
                              {item.risk.risk_score}/100
                            </td>
                            <td>{formatDate(item.incident.created_at)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              {selectedIncident && (
                <section className="panel" style={{ marginBottom: "20px" }}>
                  <div className="panel-heading">
                    <div>
                      <p className="eyebrow">INCIDENT DETAILS</p>
                      <h2>{formatIncidentTitle(selectedIncident.incident.title)}</h2>
                      <p>Incident ID: {selectedIncident.incident.id}</p>
                    </div>
                    <span className="severity">
                      {formatSeverity(
                        selectedIncident.incident.severity
                      ).toUpperCase()}
                    </span>
                  </div>

                  <p
                    style={{
                      color: "#aab7cb",
                      fontSize: "13px",
                      lineHeight: 1.7,
                    }}
                  >
                    {formatIncidentDescription(selectedIncident.incident.description)}
                  </p>

                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns:
                        "repeat(auto-fit, minmax(150px, 1fr))",
                      gap: "12px",
                      margin: "20px 0",
                    }}
                  >
                    <div className="metric-card">
                      <span className="metric-label">RISK SCORE</span>
                      <strong className="red">
                        {selectedIncident.risk.risk_score}/100
                      </strong>
                      <span className="metric-note">
                        {selectedIncident.risk.risk_level.toUpperCase()}
                      </span>
                    </div>

                    <div className="metric-card">
                      <span className="metric-label">RTO TARGET</span>
                      <strong>
                        {selectedIncident.incident.rto_minutes}
                      </strong>
                      <span className="metric-note">Minutes</span>
                    </div>

                    <div className="metric-card">
                      <span className="metric-label">RPO TARGET</span>
                      <strong>
                        {selectedIncident.incident.rpo_minutes}
                      </strong>
                      <span className="metric-note">Minutes</span>
                    </div>

                    <div className="metric-card">
                      <span className="metric-label">CURRENT STATUS</span>
                      <strong style={{ fontSize: "17px" }}>
                        {formatStatus(selectedIncident.incident.status)}
                      </strong>
                      <span className="metric-note">Incident lifecycle</span>
                    </div>
                  </div>

                  <div style={{ margin: "24px 0" }}>
                    <h3 style={{ fontSize: "14px", marginBottom: "14px" }}>
                      Incident lifecycle
                    </h3>

                    <div
                      style={{
                        display: "grid",
                        gridTemplateColumns:
                          "repeat(auto-fit, minmax(130px, 1fr))",
                        gap: "9px",
                      }}
                    >
                      {STATUS_STEPS.map((step, index) => {
                        const currentIndex = STATUS_STEPS.indexOf(
                          selectedIncident.incident.status
                        );
                        const isComplete =
                          currentIndex >= 0 && index <= currentIndex;
                        const isCurrent =
                          selectedIncident.incident.status === step;

                        return (
                          <div
                            key={step}
                            style={{
                              padding: "12px",
                              borderRadius: "8px",
                              border: isCurrent
                                ? "1px solid #7796f5"
                                : "1px solid #26354e",
                              background: isComplete
                                ? "#1b2945"
                                : "#101a2b",
                              color: isComplete ? "#dce6ff" : "#8795ad",
                            }}
                          >
                            <small
                              style={{
                                display: "block",
                                marginBottom: "6px",
                                color: isCurrent ? "#91a9f8" : "inherit",
                              }}
                            >
                              STEP {index + 1}
                            </small>
                            <strong style={{ fontSize: "11px" }}>
                              {formatStatus(step)}
                            </strong>
                            {isCurrent && (
                              <small
                                style={{
                                  display: "block",
                                  marginTop: "6px",
                                  color: "#91a9f8",
                                }}
                              >
                                Current stage
                              </small>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "12px",
                      flexWrap: "wrap",
                      marginBottom: "20px",
                    }}
                  >
                    {STATUS_FDÜŞÜK[selectedIncident.incident.status] ? (
                      <button
                        type="button"
                        style={primaryButtonStyle}
                        disabled={updatingStatus}
                        onClick={() =>
                          void advanceIncidentStatus(
                            selectedIncident.incident
                          )
                        }
                      >
                        {updatingStatus
                          ? "Updating..."
                          : `Advance to: ${formatStatus(
                              STATUS_FDÜŞÜK[selectedIncident.incident.status]
                            )}`}
                      </button>
                    ) : (
                      <span className="count-badge">INCIDENT RESOLVED</span>
                    )}

                    <span className="metric-note">
                      Status changes are recorded in the audit log.
                    </span>
                  </div>

                  <h3 style={{ fontSize: "14px", marginTop: "25px" }}>
                    Affected services
                  </h3>

                  <div
                    style={{
                      display: "flex",
                      gap: "8px",
                      flexWrap: "wrap",
                    }}
                  >
                    {selectedIncident.incident.affected_services.map(
                      (service) => (
                        <span key={service} className="count-badge">
                          {service}
                        </span>
                      )
                    )}
                  </div>

                  <p className="metric-note" style={{ marginTop: "18px" }}>
                    Created: {formatDate(selectedIncident.incident.created_at)}
                  </p>

                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns:
                        "repeat(auto-fit, minmax(230px, 1fr))",
                      gap: "25px",
                      marginTop: "28px",
                    }}
                  >
                    <div>
                      <h3 style={{ fontSize: "14px" }}>
                        Risk factor analysis
                      </h3>
                      {Object.entries(
                        selectedIncident.risk.factor_scores ?? {}
                      ).map(([key, value]) => (
                        <div
                          key={key}
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            gap: "12px",
                            padding: "12px 0",
                            borderBottom: "1px solid #253149",
                            fontSize: "12px",
                          }}
                        >
                          <span style={{ color: "#aab7cb" }}>
                            {factorLabels[key] ?? formatFactorLabel(key)}
                          </span>
                          {value === null || value === undefined ? (
                            <span
                              title={
                                key === "regional_exposure"
                                  ? formatRegionalExposureReason(
                                      selectedIncident.risk
                                        .regional_exposure_diagnostics
                                        ?.unavailable_reason
                                    )
                                  : "Bu faktör için veri mevcut değil."
                              }
                              style={{ color: "#aab7cb", fontWeight: 600 }}
                            >
                              No data
                            </span>
                          ) : (
                            <strong>{formatNumber(value, 0)}/100</strong>
                          )}
                        </div>
                      ))}
                    </div>

                    <div>
                      <h3 style={{ fontSize: "14px" }}>
                        Weighted contributions
                      </h3>
                      {Object.entries(
                        selectedIncident.risk.weighted_contributions ?? {}
                      ).map(([key, value]) => (
                        <div
                          key={key}
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            gap: "12px",
                            padding: "12px 0",
                            borderBottom: "1px solid #253149",
                            fontSize: "12px",
                          }}
                        >
                          <span style={{ color: "#aab7cb" }}>
                            {factorLabels[key] ?? formatFactorLabel(key)}
                          </span>
                          <strong>{formatNumber(value)}</strong>
                        </div>
                      ))}
                    </div>
                  </div>
                </section>
              )}

              <section className="panel recovery-panel">
                <div className="panel-heading">
                  <div>
                    <h2>Recovery Intelligence</h2>
                    <p>
                      Recommendations for the selected incident. These recommendations are informational and are not applied automatically.
                    </p>
                  </div>
                  <span className="recommendation-count">
                    {recommendations.length} RECOMMENDATIONS
                  </span>
                </div>

                {!selectedIncident ? (
                  <div className="empty-state">
                    <strong>Select an incident</strong>
                    <p>
                      Select an incident above to view recovery recommendations.

                    </p>
                  </div>
                ) : recommendations.length === 0 ? (
                  <div className="empty-state">
                    <strong>No recovery recommendations found</strong>
                    <p>
                      The recovery engine did not generate recommendations for this incident.

                    </p>
                  </div>
                ) : (
                  recommendations.map((item, index) => (
                    <div
                      className="recovery-item"
                      key={`${item.action}-${index}`}
                    >
                      <span
                        className={`priority ${
                          item.priority.toLowerCase() === "critical"
                            ? "critical"
                            : "high"
                        }`}
                      >
                        {String(index + 1).padStart(2, "0")}
                      </span>
                      <div>
                        <strong>{item.action}</strong>
                        <p>
                          {item.description ??
                            "Action recommended by the recovery engine."}
                        </p>
                      </div>
                      <span className="priority-label">
                        {formatPriority(item.priority)}
                      </span>
                    </div>
                  ))
                )}

                <p className="metric-note">
                  Execution mode:{" "}
                  {formatExecutionMode(selectedIncident?.recovery.execution_mode)}
                </p>
              </section>

              <footer>
                RecoverAI · Engineering & Consulting Initiative
                <span>
                  TAILORED DISASTER RECOVERY SERVICES · RECOMMENDATION ONLY
                </span>
              </footer>
            </>
          )}
        </section>
      </main>
    </div>
  );
}

export default App;
