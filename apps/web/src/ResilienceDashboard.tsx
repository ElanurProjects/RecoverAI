
import { useCallback, useEffect, useState } from "react";
import ResilienceReport from "./ResilienceReport";
import { apiRequest } from "./api";
import "./ResilienceDashboard.css";

type RegionRisk = {
  id: string;
  name: string;
  code: string;
  cloud_provider?: string | null;
  location?: string | null;
  status: string;
  recovery_mode: string;
  assigned_service_count: number;
  critical_exposure_service_count: number;
  high_exposure_service_count: number;
  moderate_exposure_service_count: number;
  average_exposure_score: number;
  highest_exposure_score: number;
  risk_density_score: number;
  risk_level: string;
  region_priority_score: number;
  region_priority_level: string;
  region_priority_rank: number | null;
  region_priority_components: Record<string, number>;
  region_priority_reasons: string[];
  services: {
    service: string;
    resilience_exposure_score: number;
    exposure_level: string;
  }[];
};

type RegionRiskSummary = {
  region_count: number;
  assessed_region_count: number;
  assigned_service_count: number;
  unassigned_service_count: number;
  critical_exposure_service_count: number;
  high_exposure_service_count: number;
  moderate_exposure_service_count: number;
  average_region_priority_score: number;
  highest_risk_region: RegionRisk | null;
  priority_level_counts: Record<string, number>;
  regions: RegionRisk[];
  regional_priority_assessments: RegionRisk[];
  unassigned_services: {
    service: string;
    resilience_exposure_score: number;
    exposure_level: string;
  }[];
  priority_method?: {
    weights: Record<string, number>;
    description: string;
  };
  method: string;
  limitations: string[];
};

type ServiceAssessment = {
  service: string;
  environment?: string;
  operational_status?: string;
  criticality_score: number;
  rto_minutes?: number;
  rpo_minutes?: number;
  region?: {
    id: string;
    name: string;
    code: string;
    status: string;
    recovery_mode: string;
  } | null;
  region_assignment_status?: string;
  direct_dependents: number;
  dependent_services?: string[];
  downstream_impact_count: number;
  resilience_exposure_score: number;
  exposure_level?: string;
  potential_single_point_of_failure: boolean;
  impacted_services: {
    service: string;
    dependency_depth: number;
    impact_level: string;
  }[];
  recommendations: string[];
  assessment_basis?: string;
  assessment_limitations?: string[];
  status?: string;
};

type PlatformAssessment = {
  tenant_id?: string;
  platform?: string;
  service_count: number;
  dependency_count: number;
  region_count?: number;
  assigned_service_count?: number;
  unassigned_service_count?: number;
  potential_single_points_of_failure: number;
  highest_exposure_score: number;
  average_region_priority_score?: number;
  highest_priority_region?: RegionRisk | null;
  regional_priority_assessments?: RegionRisk[];
  priority_level_counts?: Record<string, number>;
  regions?: RegionRisk[];
  region_risk_summary?: RegionRiskSummary;
  service_assessments: ServiceAssessment[];
  assessment_basis?: string;
  assessment_limitations?: string[];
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

  return value
    .replaceAll("_", " ")
    .replaceAll("-", " ");
}

function getScoreColor(score: number): string {
  if (score >= 80) return "#ff7488";
  if (score >= 60) return "#f0bc62";
  if (score >= 40) return "#7796f5";
  return "#42d69b";
}

function getRegionRiskColor(level: string): string {
  if (level === "critical") return "#ff7488";
  if (level === "high") return "#f0bc62";
  if (level === "moderate") return "#7796f5";
  return "#42d69b";
}

function getPriorityColor(level: string): string {
  if (level === "critical") return "#ff7488";
  if (level === "high") return "#f0bc62";
  if (level === "moderate") return "#7796f5";
  if (level === "low") return "#42d69b";
  return "#9aa8bd";
}

function formatComponentLabel(value: string): string {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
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
        regions: result.regions ?? [],
        regional_priority_assessments:
          result.regional_priority_assessments ?? [],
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

  const regionSummary = data?.region_risk_summary;

  // Prefer the nested summary when populated.
  // If it is empty, fall back to the platform-level region list.
  const summaryRegions = regionSummary?.regions ?? [];
  const platformRegions = data?.regions ?? [];

  const regions =
    summaryRegions.length > 0
      ? summaryRegions
      : platformRegions;

  // An empty array is valid data, but it must not prevent
  // the dashboard from using another available priority list.
  const summaryPriorityRegions =
    regionSummary?.regional_priority_assessments ?? [];

  const platformPriorityRegions =
    data?.regional_priority_assessments ?? [];

  const priorityRegions =
    summaryPriorityRegions.length > 0
      ? summaryPriorityRegions
      : platformPriorityRegions.length > 0
        ? platformPriorityRegions
        : regions.filter(
            (region) => region.assigned_service_count > 0
          );

  const highestPriorityRegion =
    data?.highest_priority_region ??
    regionSummary?.highest_risk_region ??
    priorityRegions[0] ??
    null;

  const assignedServiceCount =
    regionSummary?.assigned_service_count ??
    data?.assigned_service_count ??
    0;

  const unassignedServiceCount =
    regionSummary?.unassigned_service_count ??
    data?.unassigned_service_count ??
    0;

  const averagePriority =
    data?.average_region_priority_score ??
    regionSummary?.average_region_priority_score ??
    0;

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
              potential failure propagation, regional risk concentration,
              recovery priorities, and improvement opportunities.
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
                <span>Highest Service Exposure</span>
                <strong>
                  {data.highest_exposure_score}/100
                </strong>
              </div>
            </div>

            <div className="resilience-region-section">
              <div className="resilience-region-heading">
                <div>
                  <span className="resilience-eyebrow">
                    MULTI-REGION INTELLIGENCE
                  </span>

                  <h3>Regional Risk and Recovery Priority</h3>

                  <p>
                    Regional risk concentration and weighted recovery
                    prioritization based on configured service inventory.
                  </p>
                </div>

                <span className="resilience-status">
                  HEURISTIC ANALYSIS
                </span>
              </div>

              <div className="resilience-region-metrics">
                <div className="resilience-metric">
                  <span>Configured Regions</span>
                  <strong>
                    {data.region_count ?? regions.length}
                  </strong>
                </div>

                <div className="resilience-metric">
                  <span>Assigned Services</span>
                  <strong>{assignedServiceCount}</strong>
                </div>

                <div className="resilience-metric">
                  <span>Unassigned Services</span>
                  <strong>{unassignedServiceCount}</strong>
                </div>

                <div className="resilience-metric">
                  <span>Average Regional Priority</span>
                  <strong>{averagePriority}/100</strong>
                </div>
              </div>

              {highestPriorityRegion ? (
                <div className="resilience-highest-region">
                  <div>
                    <span>Highest Recovery Priority</span>

                    <strong>
                      {highestPriorityRegion.name} (
                      {highestPriorityRegion.code})
                    </strong>

                    <small>
                      Priority rank #
                      {highestPriorityRegion.region_priority_rank ?? 1}
                      {" · "}
                      {highestPriorityRegion.assigned_service_count}
                      {" assigned service(s) · "}
                      {formatLabel(
                        highestPriorityRegion.region_priority_level
                      )}
                    </small>
                  </div>

                  <strong className="resilience-region-density">
                    {highestPriorityRegion.region_priority_score}/100
                  </strong>
                </div>
              ) : (
                <div className="resilience-empty">
                  No region has assigned services available for
                  regional priority assessment.
                </div>
              )}

              {priorityRegions.length > 0 && (
                <div className="resilience-region-list">
                  <h4>Regional Recovery Priority Ranking</h4>

                  {priorityRegions.map((region) => (
                    <article
                      className="resilience-region-item"
                      key={region.id}
                    >
                      <div className="resilience-region-item-heading">
                        <div>
                          <strong>
                            #{region.region_priority_rank ?? "—"}{" "}
                            {region.name} ({region.code})
                          </strong>

                          <small>
                            {region.assigned_service_count} service(s)
                            {" · "}
                            {formatLabel(region.status)}
                            {" · "}
                            {formatLabel(region.recovery_mode)}
                          </small>
                        </div>

                        <span
                          style={{
                            color: getPriorityColor(
                              region.region_priority_level
                            ),
                            fontWeight: 700,
                          }}
                        >
                          {region.region_priority_score}/100
                        </span>
                      </div>

                      <div
                        className="resilience-region-bar"
                        role="progressbar"
                        aria-label={`${region.name} recovery priority`}
                        aria-valuenow={region.region_priority_score}
                        aria-valuemin={0}
                        aria-valuemax={100}
                      >
                        <div
                          style={{
                            width: `${Math.min(
                              100,
                              Math.max(0, region.region_priority_score)
                            )}%`,
                            backgroundColor: getPriorityColor(
                              region.region_priority_level
                            ),
                          }}
                        />
                      </div>

                      <div className="resilience-region-breakdown">
                        <span>
                          Priority:{" "}
                          {formatLabel(region.region_priority_level)}
                        </span>

                        <span>
                          Risk density: {region.risk_density_score}%
                        </span>

                        <span>
                          Average exposure: {region.average_exposure_score}/100
                        </span>

                        <span>
                          Maximum exposure: {region.highest_exposure_score}/100
                        </span>

                        <span>
                          Critical services:{" "}
                          {region.critical_exposure_service_count}
                        </span>

                        <span>
                          High exposure services:{" "}
                          {region.high_exposure_service_count}
                        </span>
                      </div>

                      {Object.keys(
                        region.region_priority_components ?? {}
                      ).length > 0 && (
                        <div style={{ marginTop: 12 }}>
                          <strong>Priority score components</strong>

                          <div className="resilience-region-breakdown">
                            {Object.entries(
                              region.region_priority_components
                            ).map(([key, value]) => (
                              <span key={key}>
                                {formatComponentLabel(key)}: {value}/100
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {region.region_priority_reasons?.length > 0 && (
                        <div style={{ marginTop: 12 }}>
                          <strong>Why this region has this priority</strong>

                          <ul className="resilience-recommendations">
                            {region.region_priority_reasons.map(
                              (reason, index) => (
                                <li key={`${region.id}-${index}`}>
                                  {reason}
                                </li>
                              )
                            )}
                          </ul>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              )}

              {regions.length > 0 && (
                <div className="resilience-region-list">
                  <h4>Regional Risk Concentration</h4>

                  {regions.map((region) => (
                    <article
                      className="resilience-region-item"
                      key={`risk-${region.id}`}
                    >
                      <div className="resilience-region-item-heading">
                        <div>
                          <strong>
                            {region.name} ({region.code})
                          </strong>

                          <small>
                            {region.assigned_service_count} service(s)
                            {" · "}
                            {formatLabel(region.risk_level)} exposure
                          </small>
                        </div>

                        <span
                          style={{
                            color: getRegionRiskColor(region.risk_level),
                          }}
                        >
                          {region.risk_density_score}%
                        </span>
                      </div>

                      <div
                        className="resilience-region-bar"
                        role="progressbar"
                        aria-label={`${region.name} risk density`}
                        aria-valuenow={region.risk_density_score}
                        aria-valuemin={0}
                        aria-valuemax={100}
                      >
                        <div
                          style={{
                            width: `${Math.min(
                              100,
                              Math.max(0, region.risk_density_score)
                            )}%`,
                            backgroundColor: getRegionRiskColor(
                              region.risk_level
                            ),
                          }}
                        />
                      </div>

                      <div className="resilience-region-breakdown">
                        <span>
                          Critical: {region.critical_exposure_service_count}
                        </span>

                        <span>
                          High: {region.high_exposure_service_count}
                        </span>

                        <span>
                          Moderate: {region.moderate_exposure_service_count}
                        </span>

                        <span>
                          Average: {region.average_exposure_score}/100
                        </span>

                        <span>
                          Maximum: {region.highest_exposure_score}/100
                        </span>
                      </div>
                    </article>
                  ))}
                </div>
              )}

              {unassignedServiceCount > 0 && (
                <div className="resilience-unassigned-note">
                  <strong>
                    {unassignedServiceCount} service(s) without region assignment
                  </strong>

                  <p>
                    These services are excluded from regional risk density
                    and regional priority calculations and are reported
                    separately.
                  </p>
                </div>
              )}

              <p className="metric-note">
                Risk density measures the percentage of assigned services
                with exposure scores of 60 or higher. Regional priority is
                a separate weighted decision-support score. Neither value
                represents a measured probability of regional failure.
              </p>

              {regionSummary?.priority_method?.description && (
                <p className="metric-note">
                  Priority method:{" "}
                  {regionSummary.priority_method.description}
                </p>
              )}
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
                            {service.region?.name
                              ? `Region: ${service.region.name}`
                              : "Region unassigned"}
                            {" · "}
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
                        <strong>{selected.direct_dependents}</strong>
                      </div>

                      <div>
                        <span>Downstream Impact</span>
                        <strong>
                          {selected.downstream_impact_count}
                        </strong>
                      </div>

                      <div>
                        <span>Region</span>
                        <strong>
                          {selected.region?.name ?? "Unassigned"}
                        </strong>
                      </div>

                      <div>
                        <span>RTO</span>
                        <strong>
                          {selected.rto_minutes != null
                            ? `${selected.rto_minutes} min`
                            : "—"}
                        </strong>
                      </div>

                      <div>
                        <span>RPO</span>
                        <strong>
                          {selected.rpo_minutes != null
                            ? `${selected.rpo_minutes} min`
                            : "—"}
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
                Regional risk density is a concentration indicator.
                Regional priority is a weighted decision-support score
                based on configured inventory and metadata. Neither is a
                measured probability of regional failure.
              </p>

              <p>
                RecoverAI does not automatically inspect live infrastructure,
                validate backup integrity, confirm replication, or execute
                failover operations. Actual engineering assessments and
                implementation require authorized access and
                project-specific validation.
              </p>

              {data.assessment_basis && (
                <small>
                  Assessment basis: {formatLabel(data.assessment_basis)}
                </small>
              )}

              {data.assessment_limitations?.map((limitation, index) => (
                <small key={`limitation-${index}`}>
                  • {limitation}
                </small>
              ))}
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
