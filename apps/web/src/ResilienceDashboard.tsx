
import { useCallback, useEffect, useState } from "react";
import ResilienceReport from "./ResilienceReport";
import { apiRequest } from "./api";
import "./ResilienceDashboard.css";

type ServiceAssessment = {
  service: string;
  criticality_score: number;
  direct_dependents: number;
  downstream_impact_count: number;
  resilience_exposure_score: number;
  potential_single_point_of_failure: boolean;
  impacted_services: {
    service: string;
    dependency_depth: number;
    impact_level: string;
  }[];
  recommendations: string[];
  assessment_basis?: string;
  status?: string;
};

type PlatformAssessment = {
  tenant_id?: string;
  platform?: string;
  service_count: number;
  dependency_count: number;
  potential_single_points_of_failure: number;
  highest_exposure_score: number;
  service_assessments: ServiceAssessment[];
  assessment_basis?: string;
  status?: string;
};

function scoreLabel(score: number): string {
  if (score >= 80) return "Critical";
  if (score >= 60) return "High";
  if (score >= 40) return "Moderate";
  return "Low";
}

function scoreClass(score: number): string {
  return `score-${scoreLabel(score).toLowerCase()}`;
}

function formatLabel(value?: string): string {
  if (!value) return "Not specified";
  return value.replaceAll("_", " ");
}

function getScoreColor(score: number): string {
  if (score >= 80) return "#ff7488";
  if (score >= 60) return "#f0bc62";
  if (score >= 40) return "#7796f5";
  return "#42d69b";
}

export default function ResilienceDashboard() {
  const [data, setData] = useState<PlatformAssessment | null>(null);
  const [selected, setSelected] = useState<ServiceAssessment | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const loadAssessment = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const result = await apiRequest<PlatformAssessment>(
        "/resilience/assessment"
      );

      const assessments = result.service_assessments ?? [];

      setData({
        ...result,
        service_assessments: assessments,
      });

      setSelected((current) => {
        if (!current) return assessments[0] ?? null;

        return (
          assessments.find(
            (service) => service.service === current.service
          ) ??
          assessments[0] ??
          null
        );
      });
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load the resilience assessment."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAssessment();
  }, [loadAssessment, refreshKey]);

  const assessments = data?.service_assessments ?? [];

  return (
    <>
      <section className="resilience-panel">
        <div className="resilience-heading">
          <div>
            <span className="resilience-eyebrow">
              INFRASTRUCTURE INTELLIGENCE
            </span>

            <h2>Service Resilience Assessment</h2>

            <p>
              Review registered services, configured dependencies,
              potential failure propagation, and recovery improvement
              opportunities.
            </p>
          </div>

          <span className="resilience-status">
            CONFIGURATION-BASED
          </span>
        </div>

        {data && !loading && (
          <div
            style={{
              display: "flex",
              justifyContent: "flex-end",
              marginBottom: 14,
            }}
          >
            <button
              type="button"
              className="secondary"
              onClick={() => setRefreshKey((current) => current + 1)}
              disabled={loading}
            >
              Refresh Assessment
            </button>
          </div>
        )}

        {loading && (
          <div className="resilience-message" role="status">
            Loading tenant resilience assessment...
          </div>
        )}

        {error && (
          <div className="resilience-error" role="alert">
            <strong>Assessment unavailable</strong>
            <p>{error}</p>

            <button
              type="button"
              className="secondary"
              onClick={() => setRefreshKey((current) => current + 1)}
            >
              Try Again
            </button>
          </div>
        )}

        {!loading && data && !error && (
          <>
            <div className="resilience-assessment-meta">
              <span>
                <strong>Tenant:</strong>{" "}
                {data.tenant_id ?? "Authenticated tenant"}
              </span>

              <span>
                <strong>Assessment:</strong>{" "}
                {formatLabel(data.status ?? "generated")}
              </span>
            </div>

            <div className="resilience-metrics">
              <div className="resilience-metric">
                <span>Registered Services</span>
                <strong>{data.service_count}</strong>
              </div>

              <div className="resilience-metric">
                <span>Configured Dependencies</span>
                <strong>{data.dependency_count}</strong>
              </div>

              <div className="resilience-metric">
                <span>Potential Failure Points</span>
                <strong>
                  {data.potential_single_points_of_failure}
                </strong>
              </div>

              <div className="resilience-metric">
                <span>Highest Exposure</span>
                <strong>
                  {data.highest_exposure_score}/100
                </strong>
              </div>
            </div>

            {assessments.length === 0 ? (
              <div className="resilience-empty">
                <h3>No services registered</h3>
                <p>
                  Add services and configure their dependencies in
                  Service Inventory to generate a resilience assessment.
                </p>
              </div>
            ) : (
              <div className="resilience-content">
                <div className="resilience-service-list">
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      gap: 10,
                      flexWrap: "wrap",
                    }}
                  >
                    <h3>Service Exposure Ranking</h3>
                    <span className="count-badge">
                      {assessments.length} SERVICES
                    </span>
                  </div>

                  {assessments.map((service) => {
                    const isSelected =
                      selected?.service === service.service;

                    return (
                      <button
                        key={service.service}
                        type="button"
                        className={`resilience-service ${
                          isSelected ? "selected" : ""
                        }`}
                        onClick={() => setSelected(service)}
                        aria-pressed={isSelected}
                      >
                        <span style={{ minWidth: 0 }}>
                          <strong>{service.service}</strong>

                          <small>
                            {service.potential_single_point_of_failure
                              ? "Potential dependency risk"
                              : "Configured service"}
                          </small>
                        </span>

                        <span
                          className="resilience-score"
                          style={{
                            color: getScoreColor(
                              service.resilience_exposure_score
                            ),
                          }}
                        >
                          {service.resilience_exposure_score}
                        </span>
                      </button>
                    );
                  })}
                </div>

                {selected && (
                  <div className="resilience-details">
                    <span className="resilience-eyebrow">
                      SERVICE ANALYSIS
                    </span>

                    <h3>{selected.service}</h3>

                    <div className="resilience-score-card">
                      <div>
                        <span>Exposure Score</span>
                        <strong>
                          {selected.resilience_exposure_score}/100
                        </strong>
                      </div>

                      <span
                        className={`score-level ${scoreClass(
                          selected.resilience_exposure_score
                        )}`}
                      >
                        {scoreLabel(
                          selected.resilience_exposure_score
                        )}
                      </span>
                    </div>

                    <div className="resilience-detail-grid">
                      <div>
                        <span>Criticality</span>
                        <strong>
                          {selected.criticality_score}/100
                        </strong>
                      </div>

                      <div>
                        <span>Direct Dependents</span>
                        <strong>
                          {selected.direct_dependents}
                        </strong>
                      </div>

                      <div>
                        <span>Downstream Impact</span>
                        <strong>
                          {selected.downstream_impact_count}
                        </strong>
                      </div>
                    </div>

                    <h4>Potentially Impacted Services</h4>

                    <div className="resilience-tags">
                      {selected.impacted_services.length > 0 ? (
                        selected.impacted_services.map((item) => (
                          <span
                            key={`${item.service}-${item.dependency_depth}`}
                            title={`Dependency depth: ${item.dependency_depth}`}
                          >
                            {item.service}
                            {" · "}
                            {formatLabel(item.impact_level)}
                            {" · Depth "}
                            {item.dependency_depth}
                          </span>
                        ))
                      ) : (
                        <p>
                          No downstream services identified in the
                          configured dependency records.
                        </p>
                      )}
                    </div>

                    <h4>Improvement Recommendations</h4>

                    {selected.recommendations.length > 0 ? (
                      <ul className="resilience-recommendations">
                        {selected.recommendations.map(
                          (recommendation, index) => (
                            <li key={`${index}-${recommendation}`}>
                              {recommendation}
                            </li>
                          )
                        )}
                      </ul>
                    ) : (
                      <p>No recommendations generated.</p>
                    )}

                    {selected.assessment_basis && (
                      <p className="metric-note">
                        Assessment basis:{" "}
                        {formatLabel(selected.assessment_basis)}
                      </p>
                    )}
                  </div>
                )}
              </div>
            )}

            <div className="resilience-disclaimer">
              <strong>Assessment Scope and Limitations</strong>

              <p>
                This assessment uses the authenticated tenant's registered
                service inventory, configured dependency records, and
                declared criticality values. Exposure scores and potential
                single points of failure are heuristic indicators, not
                verified production measurements.
              </p>

              <p>
                RecoverAI does not automatically inspect live infrastructure,
                validate backup integrity, or execute failover operations.
                Actual engineering assessments and implementation require
                authorized access and project-specific validation.
              </p>

              {data.assessment_basis && (
                <small>
                  Assessment basis: {formatLabel(data.assessment_basis)}
                </small>
              )}
            </div>
          </>
        )}

        {!loading && !data && !error && (
          <div className="resilience-empty">
            <h3>No assessment data available</h3>
            <p>
              The API returned no assessment data. Refresh to try again.
            </p>

            <button
              type="button"
              className="secondary"
              onClick={() => setRefreshKey((current) => current + 1)}
            >
              Refresh
            </button>
          </div>
        )}
      </section>

      <ResilienceReport />
    </>
  );
}
