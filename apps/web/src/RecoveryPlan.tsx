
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

type TargetPressureLevel = "low" | "moderate" | "elevated" | "high";

type TargetPressureSummary = {
  assessment_count: number;
  average_target_pressure_score: number | null;
  highest_target_pressure_score: number | null;
  high_pressure_service_count: number;
  elevated_pressure_service_count: number;
  target_pressure_method: string;
  target_pressure_basis: string;
};

type RegionInfo = {
  id?: string;
  name?: string;
  code?: string;
  status?: string;
  recovery_mode?: string;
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
  incident_risk_score?: number;
  service_risk_score?: number;
  service_risk_level?: string;
  target_pressure_score?: number;
  target_pressure_level?: TargetPressureLevel;
  target_pressure_method?: string;
  region?: RegionInfo | null;
  region_priority_score?: number;
};

type ServiceRiskAssessment = {
  service: string;
  incident_risk_score?: number;
  service_risk_score: number;
  service_risk_level?: string;
  criticality_score?: number;
  rto_minutes?: number;
  rpo_minutes?: number;
  rto_urgency?: number;
  rpo_urgency?: number;
  priority_score?: number;
  dependency_depth?: number;
  target_pressure_score?: number;
  target_pressure_level?: TargetPressureLevel;
  target_pressure_method?: string;
  region?: RegionInfo | null;
  region_priority_score?: number;
};

type RecoveryOrdering = {
  method: string;
  cycle_detected: boolean;
  blocked_services: string[];
  status: string;
};

type RecoveryTimeStepEstimate = {
  service?: string;
  estimated_minutes?: number;
  criticality_factor?: number;
  dependency_depth_factor?: number;
  recovery_mode_factor?: number;
  region_status_factor?: number;
  reasons?: string[];
};

type RecoveryTimePrediction = {
  available: boolean;
  status: string;
  estimated_minutes?: number | null;
  lower_bound_minutes?: number | null;
  upper_bound_minutes?: number | null;
  service_count?: number;
  confidence?: string;
  metadata_coverage_percent?: number | null;
  method?: string;
  basis?: string;
  aggregation?: string;
  step_estimates?: RecoveryTimeStepEstimate[];
  assumptions?: string[];
  limitations?: string[];
};

type DecisionRecommendation = {
  priority?: string;
  category?: string;
  title?: string;
  recommended_action?: string;
  reason?: string;
  evidence?: string[] | Record<string, unknown>;
  requires_human_approval?: boolean;
};

type DecisionRecommendations = {
  method?: string;
  recommendations?: DecisionRecommendation[];
  priority_counts?: Record<string, number>;
  limitations?: string[];
  available?: boolean;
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
  service_risk_assessments?: ServiceRiskAssessment[];
  service_risk_assessment_count?: number;
  recovery_ordering?: RecoveryOrdering;
  risk_method?: string;
  target_pressure_method?: string;
  target_pressure_summary?: TargetPressureSummary;
  recovery_time_prediction?: RecoveryTimePrediction;
  decision_recommendations?: DecisionRecommendation[] | DecisionRecommendations;
  risk_assessment?: {
    risk_score?: number;
    risk_level?: string;
  };
};

function getRiskColor(level: string): string {
  switch (level?.toLowerCase()) {
    case "critical":
      return "#ff7488";
    case "high":
      return "#f97316";
    case "medium":
    case "moderate":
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

function getTargetPressureColor(level?: string): string {
  switch (level?.toLowerCase()) {
    case "high":
      return "#ff7488";
    case "elevated":
      return "#f97316";
    case "moderate":
      return "#f0bc62";
    default:
      return "#42d69b";
  }
}

function getRecommendationColor(priority?: string): string {
  switch (priority?.toLowerCase()) {
    case "critical":
      return "#ff7488";
    case "high":
      return "#f97316";
    case "moderate":
    case "medium":
      return "#f0bc62";
    default:
      return "#42d69b";
  }
}

function formatLabel(value?: string | null): string {
  return (value || "UNKNOWN").replaceAll("_", " ").toUpperCase();
}

function safeScore(value?: number | null): string {
  return typeof value === "number" && Number.isFinite(value)
    ? `${value.toFixed(1)}/100`
    : "N/A";
}

function safeNumber(value?: number | null): string {
  return typeof value === "number" && Number.isFinite(value)
    ? String(value)
    : "N/A";
}

function safeMinutes(value?: number | null): string {
  return typeof value === "number" && Number.isFinite(value)
    ? `${value} min`
    : "N/A";
}

function Metric({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div
      className="metric-card"
      style={{ padding: 12, borderRadius: 8, minWidth: 0 }}
    >
      <span className="metric-label">{label}</span>
      <strong
        style={{
          display: "block",
          fontSize: 14,
          marginTop: 8,
          overflowWrap: "anywhere",
        }}
      >
        {value}
      </strong>
    </div>
  );
}

function TargetPressureCard({
  score,
  level,
  method,
}: {
  score?: number;
  level?: string;
  method?: string;
}) {
  if (typeof score !== "number" || !Number.isFinite(score)) {
    return (
      <div className="info-message">
        <strong>Target pressure unavailable</strong>
        <p style={{ marginBottom: 0 }}>
          The API did not provide an RTO/RPO target pressure score for this
          assessment.
        </p>
      </div>
    );
  }

  const boundedScore = Math.max(0, Math.min(100, score));
  const color = getTargetPressureColor(level);

  return (
    <div
      className="info-message"
      style={{ borderLeft: `3px solid ${color}`, marginTop: 14 }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
          flexWrap: "wrap",
        }}
      >
        <div>
          <strong>RTO/RPO Target Pressure</strong>
          <p style={{ marginBottom: 0 }}>{formatLabel(level)}</p>
        </div>
        <strong style={{ color, fontSize: 23 }}>
          {boundedScore.toFixed(1)}/100
        </strong>
      </div>

      <div
        style={{
          height: 6,
          background: "#26354e",
          borderRadius: 8,
          overflow: "hidden",
          marginTop: 12,
        }}
        role="progressbar"
        aria-label="RTO and RPO target pressure"
        aria-valuenow={boundedScore}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          style={{
            width: `${boundedScore}%`,
            height: "100%",
            background: color,
          }}
        />
      </div>

      {method && (
        <small style={{ display: "block", marginTop: 9 }}>
          Method: {method}
        </small>
      )}
    </div>
  );
}

function RegionDetails({
  region,
  priorityScore,
}: {
  region?: RegionInfo | null;
  priorityScore?: number;
}) {
  if (!region && priorityScore == null) return null;

  return (
    <div className="info-message" style={{ marginTop: 12 }}>
      <strong>Regional Recovery Context</strong>

      {region?.name && (
        <p style={{ marginBottom: 5 }}>
          Region: {region.name}
          {region.code ? ` (${region.code})` : ""}
        </p>
      )}

      {region?.status && (
        <p style={{ marginBottom: 5 }}>
          Region status: {formatLabel(region.status)}
        </p>
      )}

      {region?.recovery_mode && (
        <p style={{ marginBottom: 5 }}>
          Recovery mode: {formatLabel(region.recovery_mode)}
        </p>
      )}

      {typeof priorityScore === "number" && (
        <p style={{ marginBottom: 0 }}>
          Region priority score: {safeScore(priorityScore)}
        </p>
      )}
    </div>
  );
}

function RecoveryTimePanel({
  prediction,
}: {
  prediction?: RecoveryTimePrediction;
}) {
  if (!prediction || !prediction.available) {
    return (
      <div className="panel">
        <div className="panel-heading">
          <div>
            <h2>Recovery Time Prediction</h2>
            <p>Estimated restoration duration based on available inventory.</p>
          </div>
          <span className="status-badge">UNAVAILABLE</span>
        </div>
        <div className="info-message">
          <strong>
            {formatLabel(prediction?.status ?? "prediction_unavailable")}
          </strong>
          <p style={{ marginBottom: 0 }}>
            A recovery time estimate is not available for this plan. Check
            whether recovery steps exist and whether the dependency graph
            contains a cycle.
          </p>
        </div>
        {prediction?.limitations?.map((item, index) => (
          <p className="metric-note" key={index}>{item}</p>
        ))}
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="panel-heading">
        <div>
          <h2>Recovery Time Prediction</h2>
          <p>
            Heuristic restoration-time estimate from configured service and
            regional metadata.
          </p>
        </div>
        <span className="status-badge">
          {formatLabel(prediction.confidence ?? "unknown")} CONFIDENCE
        </span>
      </div>

      <div
        className="metric-grid"
        style={{
          gridTemplateColumns: "repeat(auto-fit, minmax(145px, 1fr))",
        }}
      >
        <Metric
          label="ESTIMATED TIME"
          value={safeMinutes(prediction.estimated_minutes)}
        />
        <Metric
          label="LOWER ESTIMATE"
          value={safeMinutes(prediction.lower_bound_minutes)}
        />
        <Metric
          label="UPPER ESTIMATE"
          value={safeMinutes(prediction.upper_bound_minutes)}
        />
        <Metric
          label="SERVICES"
          value={safeNumber(prediction.service_count)}
        />
        <Metric
          label="METADATA COVERAGE"
          value={
            typeof prediction.metadata_coverage_percent === "number"
              ? `${prediction.metadata_coverage_percent.toFixed(1)}%`
              : "N/A"
          }
        />
      </div>

      <div className="info-message">
        <strong>Prediction basis</strong>
        <p>{prediction.basis || "Not provided by the API."}</p>
        {prediction.aggregation && (
          <p style={{ marginBottom: 0 }}>
            Aggregation: {prediction.aggregation}
          </p>
        )}
      </div>

      {prediction.step_estimates &&
        prediction.step_estimates.length > 0 && (
          <div style={{ display: "grid", gap: 10, marginTop: 14 }}>
            <h3>Step-level time estimates</h3>
            {prediction.step_estimates.map((step, index) => (
              <div className="recovery-item" key={`${step.service ?? "step"}-${index}`}>
                <div>
                  <strong>{step.service || `Step ${index + 1}`}</strong>
                  <p style={{ marginBottom: 0 }}>
                    Estimated duration: {safeMinutes(step.estimated_minutes)}
                  </p>
                  {step.reasons && step.reasons.length > 0 && (
                    <ul>
                      {step.reasons.map((reason, reasonIndex) => (
                        <li key={reasonIndex}>{reason}</li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

      {prediction.assumptions && prediction.assumptions.length > 0 && (
        <div className="info-message" style={{ marginTop: 14 }}>
          <strong>Assumptions</strong>
          <ul style={{ marginBottom: 0 }}>
            {prediction.assumptions.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {prediction.limitations && prediction.limitations.length > 0 && (
        <div className="info-message" style={{ marginTop: 14 }}>
          <strong>Limitations</strong>
          <ul style={{ marginBottom: 0 }}>
            {prediction.limitations.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {prediction.method && (
        <p className="metric-note">Method: {prediction.method}</p>
      )}
    </div>
  );
}

function ExplainableRecommendationsPanel({
  value,
}: {
  value?: DecisionRecommendation[] | DecisionRecommendations;
}) {
  const recommendations = Array.isArray(value)
    ? value
    : value?.recommendations ?? [];

  const method = Array.isArray(value) ? undefined : value?.method;
  const limitations = Array.isArray(value) ? [] : value?.limitations ?? [];

  return (
    <div className="panel">
      <div className="panel-heading">
        <div>
          <h2>Explainable Decision Recommendations</h2>
          <p>
            Rule-based decision support with evidence and human review
            requirements.
          </p>
        </div>
        <span className="count-badge">
          {recommendations.length} RECOMMENDATIONS
        </span>
      </div>

      {recommendations.length === 0 ? (
        <div className="info-message">
          <strong>No decision recommendations returned</strong>
          <p style={{ marginBottom: 0 }}>
            The API did not provide explainable decision recommendations for
            this plan.
          </p>
        </div>
      ) : (
        <div style={{ display: "grid", gap: 12 }}>
          {recommendations.map((item, index) => {
            const color = getRecommendationColor(item.priority);
            const evidence = item.evidence;

            return (
              <article
                className="incident-card"
                key={`${item.category ?? "recommendation"}-${index}`}
                style={{ borderLeft: `3px solid ${color}` }}
              >
                <div className="incident-card-header">
                  <div style={{ minWidth: 0 }}>
                    <span className="metric-label">
                      {formatLabel(item.category ?? "GENERAL")}
                    </span>
                    <h3 style={{ marginTop: 7 }}>
                      {item.title || `Recommendation ${index + 1}`}
                    </h3>
                  </div>
                  <span
                    className="status-badge"
                    style={{ color, borderColor: color }}
                  >
                    {formatLabel(item.priority ?? "informational")}
                  </span>
                </div>

                {item.recommended_action && (
                  <div className="info-message">
                    <strong>Recommended action</strong>
                    <p style={{ marginBottom: 0 }}>
                      {item.recommended_action}
                    </p>
                  </div>
                )}

                {item.reason && (
                  <div className="info-message">
                    <strong>Why this is recommended</strong>
                    <p style={{ marginBottom: 0 }}>{item.reason}</p>
                  </div>
                )}

                {evidence && (
                  <div className="info-message">
                    <strong>Supporting evidence</strong>
                    {Array.isArray(evidence) ? (
                      <ul style={{ marginBottom: 0 }}>
                        {evidence.map((entry, evidenceIndex) => (
                          <li key={evidenceIndex}>{entry}</li>
                        ))}
                      </ul>
                    ) : (
                      <pre
                        style={{
                          whiteSpace: "pre-wrap",
                          overflowWrap: "anywhere",
                          marginBottom: 0,
                          fontSize: 12,
                        }}
                      >
                        {JSON.stringify(evidence, null, 2)}
                      </pre>
                    )}
                  </div>
                )}

                <p className="metric-note" style={{ marginBottom: 0 }}>
                  {item.requires_human_approval === false
                    ? "Human approval not marked as required by this recommendation."
                    : "Requires human review and approval. No automatic action is performed."}
                </p>
              </article>
            );
          })}
        </div>
      )}

      {method && (
        <p className="metric-note">Decision method: {method}</p>
      )}

      {limitations.length > 0 && (
        <div className="info-message" style={{ marginTop: 12 }}>
          <strong>Decision engine limitations</strong>
          <ul style={{ marginBottom: 0 }}>
            {limitations.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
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

        if (active) setIncidents(data);
      } catch (err) {
        if (active) {
          setIncidentLoadError(
            err instanceof Error
              ? err.message
              : "Incident records could not be loaded."
          );
        }
      } finally {
        if (active) setLoadingIncidents(false);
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

    const incident = incidents.find((item) => item.id === incidentId);
    setServiceName(incident?.affected_services?.[0] ?? "");
  }

  async function generatePlan(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const normalizedServiceName = serviceName.trim();

    if (!normalizedServiceName) {
      setError("Enter the service to recover.");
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
          : "Recovery plan could not be generated."
      );
    } finally {
      setLoading(false);
    }
  }

  async function downloadReport() {
    if (!result?.incident_id) {
      setError("Generate an incident-linked plan to download its PDF report.");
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
          : "PDF report could not be downloaded."
      );
    } finally {
      if (objectUrl) window.URL.revokeObjectURL(objectUrl);
      setDownloading(false);
    }
  }

  const serviceRiskAssessments =
    result?.service_risk_assessments ?? [];

  const ordering = result?.recovery_ordering;
  const cycleDetected = ordering?.cycle_detected === true;

  const displayedRiskScore =
    result?.risk_assessment?.risk_score ?? result?.risk_score;

  const displayedRiskLevel =
    result?.risk_assessment?.risk_level ?? result?.risk_level;

  const recoverySteps = result?.recovery_plan ?? [];
  const pressureSummary = result?.target_pressure_summary;

  return (
    <section
      className="recovery-planner"
      style={{ display: "grid", gap: 20 }}
    >
      <div className="page-heading">
        <div>
          <span className="eyebrow">RECOVERY MANAGEMENT</span>
          <h1>Intelligent Recovery Planner</h1>
          <p className="subtitle">
            Incident-aware recovery recommendations, target pressure,
            service prioritization, regional context, dependency analysis,
            recovery time prediction, and explainable decisions.
          </p>
        </div>
      </div>

      <form
        onSubmit={generatePlan}
        className="panel"
        style={{
          display: "grid",
          gridTemplateColumns:
            "repeat(auto-fit, minmax(min(100%, 190px), 1fr))",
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
        <div className="info-message" role="status">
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
            <span
              className={`status-badge ${selectedIncident.status.toLowerCase()}`}
            >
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
            <Metric
              label="SEVERITY"
              value={formatLabel(selectedIncident.severity)}
            />
            <Metric
              label="RTO"
              value={safeMinutes(selectedIncident.rto_minutes)}
            />
            <Metric
              label="RPO"
              value={safeMinutes(selectedIncident.rpo_minutes)}
            />
          </div>

          <p className="metric-note" style={{ marginTop: 14 }}>
            The incident risk score is calculated by the backend.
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
                  Review recommendations before taking operational action.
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
                  disabled={downloading || cycleDetected}
                >
                  {downloading ? "Preparing PDF..." : "Download Recovery PDF"}
                </button>
              )}

              <span className="metric-note">
                {cycleDetected
                  ? "Resolve the dependency cycle before treating this plan as a recovery sequence."
                  : result.incident_id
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
            <Metric label="FAILED SERVICE" value={result.failed_service} />
            <Metric
              label="RISK SCORE"
              value={safeScore(displayedRiskScore)}
            />
            <Metric
              label="RISK LEVEL"
              value={formatLabel(displayedRiskLevel)}
            />
            <Metric
              label="RECOVERY STEPS"
              value={String(result.total_steps ?? recoverySteps.length)}
            />
          </div>

          <RecoveryTimePanel prediction={result.recovery_time_prediction} />

          <ExplainableRecommendationsPanel
            value={result.decision_recommendations}
          />

          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>RTO/RPO Target Pressure</h2>
                <p>
                  Combined view of how configured recovery targets constrain
                  service restoration priorities.
                </p>
              </div>
              <span className="count-badge">
                {pressureSummary?.assessment_count ?? 0} ASSESSED
              </span>
            </div>

            {pressureSummary ? (
              <>
                <div
                  className="metric-grid"
                  style={{
                    gridTemplateColumns:
                      "repeat(auto-fit, minmax(145px, 1fr))",
                  }}
                >
                  <Metric
                    label="AVERAGE PRESSURE"
                    value={safeScore(
                      pressureSummary.average_target_pressure_score
                    )}
                  />
                  <Metric
                    label="HIGHEST PRESSURE"
                    value={safeScore(
                      pressureSummary.highest_target_pressure_score
                    )}
                  />
                  <Metric
                    label="HIGH PRESSURE SERVICES"
                    value={String(
                      pressureSummary.high_pressure_service_count
                    )}
                  />
                  <Metric
                    label="ELEVATED PRESSURE SERVICES"
                    value={String(
                      pressureSummary.elevated_pressure_service_count
                    )}
                  />
                </div>

                <div className="info-message">
                  <strong>Assessment basis</strong>
                  <p style={{ marginBottom: 0 }}>
                    {pressureSummary.target_pressure_basis}
                  </p>
                </div>

                <p className="metric-note">
                  Method: {pressureSummary.target_pressure_method}
                </p>
              </>
            ) : (
              <div className="info-message">
                <strong>Target pressure summary unavailable</strong>
                <p style={{ marginBottom: 0 }}>
                  This API response did not include aggregate RTO/RPO
                  target pressure metrics. Individual service assessments
                  may still contain pressure values.
                </p>
              </div>
            )}
          </div>

          {ordering && (
            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h2>Recovery Order Validation</h2>
                  <p>
                    Dependency-aware ordering validation for the configured
                    service graph.
                  </p>
                </div>

                <span
                  className="status-badge"
                  style={{
                    color: cycleDetected ? "#ff7488" : "#42d69b",
                  }}
                >
                  {cycleDetected ? "CYCLE DETECTED" : "ORDER VALID"}
                </span>
              </div>

              <div className="recovery-item">
                <div>
                  <strong>Ordering method</strong>
                  <p>{formatLabel(ordering.method)}</p>
                </div>
              </div>

              <div className="recovery-item">
                <div>
                  <strong>Ordering status</strong>
                  <p>{formatLabel(ordering.status)}</p>
                </div>
              </div>

              {cycleDetected && (
                <div className="error-message" role="alert">
                  <strong>Recovery sequence blocked</strong>
                  <p>
                    A dependency cycle was detected. The proposed sequence
                    must not be treated as executable.
                  </p>
                  {ordering.blocked_services?.length > 0 && (
                    <p>
                      Blocked services: {ordering.blocked_services.join(", ")}
                    </p>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>Recovery Recommendations</h2>
                <p>
                  Recommended restoration sequence based on configured
                  dependencies and service priorities.
                </p>
              </div>
              <span className="count-badge">
                {recoverySteps.length} STEPS
              </span>
            </div>

            {cycleDetected && (
              <div className="error-message" role="alert">
                <strong>Sequence not approved</strong>
                <p>
                  The dependency graph contains a cycle. No executable
                  recovery order is presented.
                </p>
              </div>
            )}

            {recoverySteps.length === 0 ? (
              <div className="empty-state">
                <strong>
                  {cycleDetected
                    ? "Recovery order unavailable"
                    : "No recovery steps returned"}
                </strong>
                <p>
                  {cycleDetected
                    ? "Correct the dependency graph before generating a new plan."
                    : "The planner did not return affected services for this scenario."}
                </p>
              </div>
            ) : (
              <div style={{ display: "grid", gap: 14 }}>
                {recoverySteps.map((step) => (
                  <article
                    key={`${step.step}-${step.service}`}
                    className="incident-card"
                  >
                    <div className="incident-card-header">
                      <div style={{ minWidth: 0 }}>
                        <span className="metric-label">
                          RECOVERY STEP {step.step}
                        </span>
                        <h3
                          style={{
                            marginTop: 7,
                            overflowWrap: "anywhere",
                          }}
                        >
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
                          {safeScore(step.priority_score)}
                        </strong>
                        <div className="metric-label">PRIORITY SCORE</div>
                      </div>
                    </div>

                    <RegionDetails
                      region={step.region}
                      priorityScore={step.region_priority_score}
                    />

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
                          width: `${Math.max(
                            0,
                            Math.min(100, step.priority_score)
                          )}%`,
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
                        gridTemplateColumns:
                          "repeat(auto-fit, minmax(115px, 1fr))",
                        gap: 10,
                        margin: "14px 0",
                      }}
                    >
                      <Metric
                        label="Criticality"
                        value={safeScore(step.criticality_score)}
                      />
                      <Metric
                        label="Service risk"
                        value={safeScore(step.service_risk_score)}
                      />
                      <Metric
                        label="RTO"
                        value={safeMinutes(step.rto_minutes)}
                      />
                      <Metric
                        label="RPO"
                        value={safeMinutes(step.rpo_minutes)}
                      />
                      <Metric
                        label="RTO urgency"
                        value={safeScore(step.rto_urgency)}
                      />
                      <Metric
                        label="RPO urgency"
                        value={safeScore(step.rpo_urgency)}
                      />
                      <Metric
                        label="Dependency depth"
                        value={safeNumber(step.dependency_depth)}
                      />
                    </div>

                    <TargetPressureCard
                      score={step.target_pressure_score}
                      level={step.target_pressure_level}
                      method={step.target_pressure_method}
                    />

                    {step.service_risk_level && (
                      <div className="card-actions">
                        <span className="metric-label">
                          SERVICE RISK LEVEL
                        </span>
                        <strong
                          style={{
                            color: getRiskColor(step.service_risk_level),
                          }}
                        >
                          {formatLabel(step.service_risk_level)}
                        </strong>
                      </div>
                    )}

                    <div className="info-message">
                      <strong>Decision rationale</strong>
                      <p style={{ marginBottom: 0 }}>{step.reason}</p>
                    </div>

                    <div className="card-actions">
                      <span className="status-badge">
                        {formatLabel(step.impact_level)}
                      </span>
                      <span className="metric-note">
                        Dependency depth: {safeNumber(step.dependency_depth)}
                      </span>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>

          {serviceRiskAssessments.length > 0 && (
            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h2>Service-Specific Risk Assessment</h2>
                  <p>
                    Individual heuristic risk and target pressure scores for
                    services in this recovery plan.
                  </p>
                </div>
                <span className="count-badge">
                  {result.service_risk_assessment_count ??
                    serviceRiskAssessments.length}{" "}
                  SERVICES
                </span>
              </div>

              <div style={{ display: "grid", gap: 12 }}>
                {serviceRiskAssessments.map((item) => (
                  <article className="incident-card" key={item.service}>
                    <div className="incident-card-header">
                      <div style={{ minWidth: 0 }}>
                        <h3 style={{ overflowWrap: "anywhere" }}>
                          {item.service}
                        </h3>
                        <span className="metric-note">
                          Criticality: {safeScore(item.criticality_score)}
                        </span>
                      </div>

                      <div style={{ textAlign: "right", flexShrink: 0 }}>
                        <strong
                          style={{
                            fontSize: 25,
                            color: getRiskColor(
                              item.service_risk_level ?? ""
                            ),
                          }}
                        >
                          {safeScore(item.service_risk_score)}
                        </strong>
                        <div className="metric-label">SERVICE RISK</div>
                        {item.service_risk_level && (
                          <span
                            style={{
                              color: getRiskColor(item.service_risk_level),
                              fontSize: 12,
                            }}
                          >
                            {formatLabel(item.service_risk_level)}
                          </span>
                        )}
                      </div>
                    </div>

                    <RegionDetails
                      region={item.region}
                      priorityScore={item.region_priority_score}
                    />

                    <div
                      style={{
                        height: 6,
                        borderRadius: 10,
                        background: "#26354e",
                        overflow: "hidden",
                        marginTop: 12,
                      }}
                    >
                      <div
                        style={{
                          width: `${Math.max(
                            0,
                            Math.min(100, item.service_risk_score)
                          )}%`,
                          height: "100%",
                          background: getRiskColor(
                            item.service_risk_level ?? ""
                          ),
                          borderRadius: 10,
                        }}
                      />
                    </div>

                    <div
                      className="metric-grid"
                      style={{
                        gridTemplateColumns:
                          "repeat(auto-fit, minmax(110px, 1fr))",
                        gap: 10,
                        marginTop: 14,
                      }}
                    >
                      <Metric
                        label="Incident risk"
                        value={safeScore(item.incident_risk_score)}
                      />
                      <Metric
                        label="RTO"
                        value={safeMinutes(item.rto_minutes)}
                      />
                      <Metric
                        label="RPO"
                        value={safeMinutes(item.rpo_minutes)}
                      />
                      <Metric
                        label="Priority"
                        value={safeScore(item.priority_score)}
                      />
                      <Metric
                        label="RTO urgency"
                        value={safeScore(item.rto_urgency)}
                      />
                      <Metric
                        label="RPO urgency"
                        value={safeScore(item.rpo_urgency)}
                      />
                      <Metric
                        label="Dependency depth"
                        value={safeNumber(item.dependency_depth)}
                      />
                    </div>

                    <TargetPressureCard
                      score={item.target_pressure_score}
                      level={item.target_pressure_level}
                      method={item.target_pressure_method}
                    />
                  </article>
                ))}
              </div>
            </div>
          )}

          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>Planning Methodology</h2>
                <p>How this recommendation was generated.</p>
              </div>
            </div>

            {result.risk_method && (
              <div className="recovery-item">
                <div>
                  <strong>Service risk formula</strong>
                  <p>{result.risk_method}</p>
                </div>
              </div>
            )}

            <div className="recovery-item">
              <div>
                <strong>Priority method</strong>
                <p>{result.priority_method || "Not available"}</p>
              </div>
            </div>

            <div className="recovery-item">
              <div>
                <strong>Target pressure method</strong>
                <p>
                  {result.target_pressure_method ||
                    pressureSummary?.target_pressure_method ||
                    "Not available"}
                </p>
              </div>
            </div>

            <div className="recovery-item">
              <div>
                <strong>Analysis basis</strong>
                <p>{result.analysis_basis || "Not available"}</p>
              </div>
            </div>

            <div className="recovery-item">
              <div>
                <strong>Execution mode</strong>
                <p>{result.execution_mode || "Not available"}</p>
              </div>
            </div>

            <div className="info-message">
              <strong>Recommendation-only mode</strong>
              <p style={{ marginBottom: 0 }}>
                These are planning recommendations based on configured tenant
                inventory, declared RTO/RPO targets, and dependency data.
                Recovery-time values are heuristic estimates, not measured
                recovery performance or verified RTO/RPO compliance. Decision
                recommendations are rule-based and require human review.
                Regional prioritization uses available configured region
                metadata. No recovery, failover, or infrastructure changes are
                executed automatically.
              </p>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
