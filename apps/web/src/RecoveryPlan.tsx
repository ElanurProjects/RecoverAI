
import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { apiRequest, downloadProtectedFile } from "./api";

type Incident = {
  id: string;
  title: string;
  severity: string;
  status: string;
  affected_services: string[];
  rto_minutes: number;
  rpo_minutes: number;
};

type RecoveryStep = {
  step: number;
  service: string;
  priority: string;
  priority_score: number;
  criticality_score: number;
  rto_minutes: number;
  rpo_minutes: number;
  rto_urgency: number;
  rpo_urgency: number;
  dependency_depth: number;
  impact_level: string;
  action: string;
  reason: string;
};

type RecoveryPlanResult = {
  tenant_id: string;
  failed_service: string;
  risk_score: number;
  risk_level: string;
  recovery_plan: RecoveryStep[];
  total_steps: number;
  priority_method: string;
  execution_mode: string;
  status: string;
  analysis_basis: string;
  incident_id?: string;
};

function getRiskColor(level: string): string {
  switch (level?.toLowerCase()) {
    case "critical":
      return "#ff7488";
    case "high":
      return "#f97316";
    case "medium":
      return "#f0bc62";
    default:
      return "#42d69b";
  }
}

function getPriorityColor(score: number): string {
  if (score >= 80) return "#ff7488";
  if (score >= 60) return "#f97316";
  if (score >= 40) return "#f0bc62";
  return "#42d69b";
}

function formatLabel(value: string): string {
  return value.replaceAll("_", " ").toUpperCase();
}

export default function RecoveryPlan() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState("");
  const [serviceName, setServiceName] = useState("");
  const [riskScore, setRiskScore] = useState(50);
  const [result, setResult] = useState<RecoveryPlanResult | null>(null);

  const [loading, setLoading] = useState(false);
  const [loadingIncidents, setLoadingIncidents] = useState(true);
  const [downloading, setDownloading] = useState(false);

  const [error, setError] = useState("");
  const [incidentLoadError, setIncidentLoadError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadIncidents() {
      try {
        setLoadingIncidents(true);
        setIncidentLoadError("");

        const data = await apiRequest<Incident[]>("/incidents");

        if (active) {
          setIncidents(data);
        }
      } catch (err) {
        if (active) {
          setIncidentLoadError(
            err instanceof Error
              ? err.message
              : "Incident kayıtları yüklenemedi."
          );
        }
      } finally {
        if (active) {
          setLoadingIncidents(false);
        }
      }
    }

    void loadIncidents();

    return () => {
      active = false;
    };
  }, []);

  const selectedIncident = incidents.find(
    (incident) => incident.id === selectedIncidentId
  );

  function handleIncidentChange(incidentId: string) {
    setSelectedIncidentId(incidentId);
    setResult(null);
    setError("");

    const incident = incidents.find(
      (item) => item.id === incidentId
    );

    setServiceName(
      incident?.affected_services?.[0] ?? ""
    );
  }

  async function generatePlan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const normalizedServiceName = serviceName.trim();

    if (!normalizedServiceName) {
      setError("Lütfen kurtarılacak servis adını girin.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const path = selectedIncidentId
        ? `/recovery/incident-plan/${encodeURIComponent(
            selectedIncidentId
          )}?failed_service=${encodeURIComponent(normalizedServiceName)}`
        : `/recovery/plan/${encodeURIComponent(
            normalizedServiceName
          )}?risk_score=${riskScore}`;

      const data = await apiRequest<RecoveryPlanResult>(path);

      setResult(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Kurtarma planı oluşturulamadı."
      );
    } finally {
      setLoading(false);
    }
  }

  async function downloadReport() {
    if (!result?.incident_id) {
      setError(
        "PDF raporu için incident bağlantılı bir plan oluşturun."
      );
      return;
    }

    setDownloading(true);
    setError("");

    let objectUrl: string | null = null;

    try {
      const path =
        `/reports/incidents/${encodeURIComponent(
          result.incident_id
        )}/recovery/pdf` +
        `?failed_service=${encodeURIComponent(result.failed_service)}`;

      const blob = await downloadProtectedFile(path);

      objectUrl = window.URL.createObjectURL(blob);

      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = `RecoverAI-${result.incident_id}-recovery-report.pdf`;

      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "PDF raporu indirilemedi."
      );
    } finally {
      if (objectUrl) {
        window.URL.revokeObjectURL(objectUrl);
      }

      setDownloading(false);
    }
  }

  return (
    <section className="recovery-planner" style={{ display: "grid", gap: 20 }}>
      <div className="page-heading">
        <div>
          <span className="eyebrow">RECOVERY MANAGEMENT</span>
          <h1>Intelligent Recovery Planner</h1>
          <p className="subtitle">
            Incident-aware recovery recommendations and priority analysis.
          </p>
        </div>
      </div>

      <form
        onSubmit={generatePlan}
        className="panel"
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 190px), 1fr))",
          gap: 16,
          alignItems: "end",
        }}
      >
        <label style={{ display: "grid", gap: 8 }}>
          <span className="metric-label">SELECT INCIDENT (OPTIONAL)</span>
          <select
            value={selectedIncidentId}
            onChange={(event) => handleIncidentChange(event.target.value)}
            disabled={loading}
          >
            <option value="">Manual recovery planning</option>
            {incidents.map((incident) => (
              <option key={incident.id} value={incident.id}>
                {incident.title} — {incident.severity.toUpperCase()}
              </option>
            ))}
          </select>
        </label>

        <label style={{ display: "grid", gap: 8 }}>
          <span className="metric-label">FAILED SERVICE</span>
          <input
            value={serviceName}
            onChange={(event) => {
              setServiceName(event.target.value);
              setResult(null);
              setError("");
            }}
            placeholder="payment-service"
            maxLength={150}
            disabled={loading}
          />
        </label>

        {!selectedIncidentId && (
          <label style={{ display: "grid", gap: 8 }}>
            <span className="metric-label">
              RISK SCORE: {riskScore}/100
            </span>
            <input
              type="range"
              min="0"
              max="100"
              value={riskScore}
              onChange={(event) => {
                setRiskScore(Number(event.target.value));
                setResult(null);
              }}
              disabled={loading}
              style={{ accentColor: "var(--blue)" }}
            />
          </label>
        )}

        <button
          type="submit"
          className="primary"
          disabled={loading || loadingIncidents}
        >
          {loading ? "Generating..." : "Generate Recovery Plan"}
        </button>
      </form>

      {loadingIncidents && (
        <div className="info-message">
          Loading incident records...
        </div>
      )}

      {incidentLoadError && (
        <div className="info-message" role="status">
          <strong>Incident list unavailable</strong>
          <p>{incidentLoadError}</p>
          Manual recovery planning remains available.
        </div>
      )}

      {selectedIncident && (
        <div className="panel">
          <div className="panel-heading">
            <div>
              <h2>Selected Incident</h2>
              <p>Incident context used for recovery planning.</p>
            </div>
            <span className={`status-badge ${selectedIncident.status.toLowerCase()}`}>
              {formatLabel(selectedIncident.status)}
            </span>
          </div>

          <h3>{selectedIncident.title}</h3>

          <div
            className="metric-grid"
            style={{
              gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))",
              marginTop: 18,
              marginBottom: 0,
            }}
          >
            <div className="metric-card">
              <span className="metric-label">SEVERITY</span>
              <strong style={{ fontSize: 18 }}>
                {formatLabel(selectedIncident.severity)}
              </strong>
            </div>

            <div className="metric-card">
              <span className="metric-label">RTO</span>
              <strong style={{ fontSize: 18 }}>
                {selectedIncident.rto_minutes} min
              </strong>
            </div>

            <div className="metric-card">
              <span className="metric-label">RPO</span>
              <strong style={{ fontSize: 18 }}>
                {selectedIncident.rpo_minutes} min
              </strong>
            </div>
          </div>

          <p className="metric-note" style={{ marginTop: 14 }}>
            The incident's risk score is calculated by the backend.
          </p>
        </div>
      )}

      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}

      {result && (
        <>
          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>Recovery Plan Generated</h2>
                <p>
                  Review the recommendations before any operational action.
                </p>
              </div>
              <span className="status-badge">
                {formatLabel(result.status)}
              </span>
            </div>

            <div className="card-actions">
              {result.incident_id && (
                <button
                  type="button"
                  className="primary"
                  onClick={() => void downloadReport()}
                  disabled={downloading}
                >
                  {downloading ? "Preparing PDF..." : "Download Recovery PDF"}
                </button>
              )}

              <span className="metric-note">
                {result.incident_id
                  ? "PDF report is linked to this incident."
                  : "Manual plans do not have an incident-linked PDF report."}
              </span>
            </div>
          </div>

          <div
            className="metric-grid"
            style={{
              gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
            }}
          >
            <div className="metric-card">
              <span className="metric-label">FAILED SERVICE</span>
              <strong style={{ fontSize: 19, overflowWrap: "anywhere" }}>
                {result.failed_service}
              </strong>
            </div>

            <div className="metric-card">
              <span className="metric-label">RISK SCORE</span>
              <strong style={{ fontSize: 28 }}>
                {result.risk_score}/100
              </strong>
            </div>

            <div className="metric-card">
              <span className="metric-label">RISK LEVEL</span>
              <strong
                style={{
                  fontSize: 19,
                  color: getRiskColor(result.risk_level),
                }}
              >
                {formatLabel(result.risk_level)}
              </strong>
            </div>

            <div className="metric-card">
              <span className="metric-label">RECOVERY STEPS</span>
              <strong style={{ fontSize: 28 }}>
                {result.total_steps}
              </strong>
            </div>
          </div>

          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>Recovery Recommendations</h2>
                <p>
                  Recommended restoration sequence based on configured dependencies.
                </p>
              </div>
              <span className="count-badge">
                {result.total_steps} STEPS
              </span>
            </div>

            {result.recovery_plan.length === 0 ? (
              <div className="empty-state">
                <strong>No recovery steps returned</strong>
                <p>
                  The planner did not return any affected services for this scenario.
                </p>
              </div>
            ) : (
              <div style={{ display: "grid", gap: 14 }}>
                {result.recovery_plan.map((step) => (
                  <article
                    key={`${step.step}-${step.service}`}
                    className="incident-card"
                  >
                    <div className="incident-card-header">
                      <div style={{ minWidth: 0 }}>
                        <span className="metric-label">
                          RECOVERY STEP {step.step}
                        </span>
                        <h3 style={{ marginTop: 7, overflowWrap: "anywhere" }}>
                          {step.service}
                        </h3>
                        <p>{step.priority}</p>
                      </div>

                      <div style={{ textAlign: "right", flexShrink: 0 }}>
                        <strong
                          style={{
                            color: getPriorityColor(step.priority_score),
                            fontSize: 25,
                          }}
                        >
                          {step.priority_score}
                        </strong>
                        <div className="metric-label">PRIORITY SCORE</div>
                      </div>
                    </div>

                    <div
                      style={{
                        height: 6,
                        borderRadius: 10,
                        background: "#26354e",
                        overflow: "hidden",
                        marginTop: 14,
                      }}
                    >
                      <div
                        style={{
                          width: `${Math.max(0, Math.min(100, step.priority_score))}%`,
                          height: "100%",
                          background: getPriorityColor(step.priority_score),
                          borderRadius: 10,
                        }}
                      />
                    </div>

                    <p style={{ marginTop: 16, lineHeight: 1.6 }}>
                      {step.action}
                    </p>

                    <div
                      className="metric-grid"
                      style={{
                        gridTemplateColumns: "repeat(auto-fit, minmax(115px, 1fr))",
                        gap: 10,
                        margin: "14px 0",
                      }}
                    >
                      <Metric label="Criticality" value={`${step.criticality_score}/100`} />
                      <Metric label="RTO" value={`${step.rto_minutes} min`} />
                      <Metric label="RPO" value={`${step.rpo_minutes} min`} />
                      <Metric label="RTO urgency" value={`${step.rto_urgency}/100`} />
                      <Metric label="RPO urgency" value={`${step.rpo_urgency}/100`} />
                      <Metric label="Dependency depth" value={String(step.dependency_depth)} />
                    </div>

                    <div className="info-message">
                      <strong>Decision rationale</strong>
                      <p style={{ marginBottom: 0 }}>{step.reason}</p>
                    </div>

                    <div className="card-actions">
                      <span className="status-badge">
                        {formatLabel(step.impact_level)}
                      </span>
                      <span className="metric-note">
                        Dependency depth: {step.dependency_depth}
                      </span>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>

          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>Planning Methodology</h2>
                <p>How this recommendation was generated.</p>
              </div>
            </div>

            <div className="recovery-item">
              <div>
                <strong>Priority method</strong>
                <p>{result.priority_method}</p>
              </div>
            </div>

            <div className="recovery-item">
              <div>
                <strong>Analysis basis</strong>
                <p>{result.analysis_basis}</p>
              </div>
            </div>

            <div className="recovery-item">
              <div>
                <strong>Execution mode</strong>
                <p>{result.execution_mode}</p>
              </div>
            </div>

            <div className="info-message">
              <strong>Recommendation-only mode</strong>
              <p style={{ marginBottom: 0 }}>
                These are planning recommendations based on configured tenant
                inventory and dependency data. No recovery, failover, or
                infrastructure changes are executed automatically.
              </p>
            </div>
          </div>
        </>
      )}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div
      className="metric-card"
      style={{ padding: 12, borderRadius: 8 }}
    >
      <span className="metric-label">{label}</span>
      <strong style={{ display: "block", fontSize: 14, marginTop: 8 }}>
        {value}
      </strong>
    </div>
  );
}
