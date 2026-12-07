
import { useEffect, useState } from "react";
import { apiRequest } from "./api";
import "./DisasterSimulation.css";

type Service = {
  id: string;
  name: string;
  status: string;
  criticality_score: number;
};

type Region = {
  id: string;
  name: string;
  code: string;
  cloud_provider: string | null;
  location: string | null;
  status: string;
  recovery_mode: string;
};

type ImpactDetail = {
  failed_service?: string;
  affected_service?: string;
  service?: string;
  dependency_depth?: number;
  impact_level?: string;
  region_name?: string | null;
  priority_score?: number;
};

type RecoveryStep = {
  step: number;
  service: string;
  recovery_depth: number;
  reason: string;
  region_name?: string | null;
  priority_score?: number;
  target_pressure_score?: number;
  target_pressure_level?: string;
  target_pressure_method?: string;
};

type SimulationResult = {
  scenario?: string;
  failed_services: string[];
  regional_failed_services?: string[];
  affected_services?: string[];
  affected_service_details?: ImpactDetail[];
  affected_count?: number;
  affected_service_count?: number;
  impact_details?: ImpactDetail[];
  recovery_sequence?: RecoveryStep[];
  recovery_order?: RecoveryStep[];
  total_recovery_steps?: number;
  impacted_region_count?: number;
  region_impact_summary?: Record<string, unknown>;
  cycle_detected?: boolean;
  blocked_services?: string[];
  status: string;
  execution_mode?: string;
  region_name?: string;
  message?: string;
};

type ScenarioDraft = {
  id: string;
  name: string;
  scenario_type: "service_failure" | "regional_outage";
  failed_services?: string[];
  region_id?: string;
};

type ScenarioMetrics = {
  status: string;
  failed_service_count: number;
  affected_service_count: number;
  impacted_region_count: number;
  recovery_step_count: number;
  failed_region_service_count: number;
  assigned_affected_service_count: number;
  cross_region_affected_count: number;
  cross_region_count_applicable: boolean;
  unassigned_affected_service_count: number;
  cycle_detected: boolean;
  recovery_blocked: boolean;
  target_pressure_assessment_count?: number;
  target_pressure_average_score?: number | null;
  target_pressure_highest_score?: number | null;
  target_pressure_high_count?: number;
  target_pressure_elevated_count?: number;
  target_pressure_method?: string | null;
  regional_priority_assessment_count?: number;
  regional_priority_average_score?: number | null;
  regional_priority_highest_score?: number | null;
  regional_priority_method?: string | null;
};

type ComparedScenario = {
  name: string;
  scenario_type: string;
  failed_services: string[];
  region_id: string | null;
  status: string;
  failed_service_count: number;
  affected_service_count: number;
  impacted_region_count: number;
  recovery_step_count: number;
  failed_region_service_count: number;
  assigned_affected_service_count: number;
  cross_region_affected_count: number;
  cross_region_count_applicable: boolean;
  unassigned_affected_service_count: number;
  cycle_detected: boolean;
  recovery_blocked: boolean;
  target_pressure_assessment_count?: number;
  target_pressure_average_score?: number | null;
  target_pressure_highest_score?: number | null;
  target_pressure_high_count?: number;
  target_pressure_elevated_count?: number;
  target_pressure_method?: string | null;
  regional_priority_assessment_count?: number;
  regional_priority_average_score?: number | null;
  regional_priority_highest_score?: number | null;
  regional_priority_method?: string | null;
};

type ScenarioComparison = {
  scenario_count: number;
  valid_scenario_count: number;
  invalid_scenario_count: number;
  comparison_available: boolean;
  highest_service_impact_scenario?: string;
  highest_service_impact_count?: number;
  most_recovery_steps_scenario?: string;
  most_recovery_steps?: number;
  highest_cross_region_impact_scenario?: string | null;
  highest_cross_region_impact_count?: number | null;
  highest_target_pressure_scenario?: string | null;
  highest_target_pressure_score?: number | null;
  scenarios_with_blocked_recovery_order?: string[];
  scenarios: ComparedScenario[];
  comparison_basis?: string[];
  target_pressure_method?: string;
  limitations?: string[];
  message?: string;
};

type ScenarioComparisonResponse = {
  tenant_id?: string;
  status: string;
  execution_mode: string;
  scenario_results: {
    name: string;
    scenario_type: string;
    failed_services: string[];
    region_id: string | null;
    status: string;
    error: string | null;
    metrics: ScenarioMetrics | null;
    simulation: Record<string, unknown> | null;
  }[];
  comparison: ScenarioComparison;
  infrastructure_modified: boolean;
  failover_executed: boolean;
  recovery_executed: boolean;
};

function formatLabel(value?: string | null): string {
  if (!value) return "UNKNOWN";
  return value.replaceAll("_", " ").toUpperCase();
}

function formatScore(value?: number | null): string {
  return typeof value === "number"
    ? `${Math.round(value)}/100`
    : "â€”";
}

function getPressureColor(score?: number | null): string {
  if (typeof score !== "number") {
    return "var(--text-secondary, #94a3b8)";
  }

  if (score >= 80) return "#ff7488";
  if (score >= 60) return "#f0bc62";
  return "#42d69b";
}

function getCriticalityColor(score: number): string {
  if (score >= 80) return "#ff7488";
  if (score >= 60) return "#f0bc62";
  if (score >= 40) return "#7796f5";
  return "#42d69b";
}

function getImpactRows(result: SimulationResult): ImpactDetail[] {
  if (result.impact_details?.length) {
    return result.impact_details;
  }

  return result.affected_service_details ?? [];
}

function getRecoverySteps(result: SimulationResult): RecoveryStep[] {
  return result.recovery_sequence ?? result.recovery_order ?? [];
}

function getAffectedCount(result: SimulationResult): number {
  if (typeof result.affected_count === "number") {
    return result.affected_count;
  }

  if (typeof result.affected_service_count === "number") {
    return result.affected_service_count;
  }

  return result.affected_services?.length ?? 0;
}

function getFailedServices(result: SimulationResult): string[] {
  return (
    result.regional_failed_services ??
    result.failed_services ??
    []
  );
}

function getAffectedServiceName(detail: ImpactDetail): string {
  return (
    detail.affected_service ??
    detail.service ??
    "Unknown service"
  );
}

export default function DisasterSimulation() {
  const [services, setServices] = useState<Service[]>([]);
  const [regions, setRegions] = useState<Region[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [selectedRegionId, setSelectedRegionId] = useState("");

  const [result, setResult] = useState<SimulationResult | null>(null);
  const [scenarioName, setScenarioName] = useState("");
  const [scenarioDrafts, setScenarioDrafts] = useState<ScenarioDraft[]>([]);
  const [comparisonResult, setComparisonResult] =
    useState<ScenarioComparisonResponse | null>(null);

  const [loadingServices, setLoadingServices] = useState(true);
  const [loadingRegions, setLoadingRegions] = useState(true);
  const [loading, setLoading] = useState(false);
  const [comparing, setComparing] = useState(false);

  const [error, setError] = useState("");
  const [inventoryError, setInventoryError] = useState("");
  const [regionError, setRegionError] = useState("");
  const [comparisonError, setComparisonError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadServices() {
      try {
        setLoadingServices(true);
        setInventoryError("");

        const data = await apiRequest<Service[]>("/inventory/services");

        if (!active) return;

        setServices(data);

        if (data.length > 0) {
          const firstCritical = data.find(
            (service) => service.criticality_score >= 80
          );

          setSelected([firstCritical?.name ?? data[0].name]);
        }
      } catch (err) {
        if (active) {
          setInventoryError(
            err instanceof Error
              ? err.message
              : "Service inventory could not be loaded."
          );
        }
      } finally {
        if (active) setLoadingServices(false);
      }
    }

    async function loadRegions() {
      try {
        setLoadingRegions(true);
        setRegionError("");

        const data = await apiRequest<Region[]>("/regions");

        if (!active) return;

        setRegions(data);

        if (data.length > 0) {
          setSelectedRegionId(data[0].id);
        }
      } catch (err) {
        if (active) {
          setRegionError(
            err instanceof Error
              ? err.message
              : "Region inventory could not be loaded."
          );
        }
      } finally {
        if (active) setLoadingRegions(false);
      }
    }

    void loadServices();
    void loadRegions();

    return () => {
      active = false;
    };
  }, []);

  function toggleService(service: string) {
    setSelected((current) =>
      current.includes(service)
        ? current.filter((item) => item !== service)
        : [...current, service]
    );

    setResult(null);
    setError("");
    setComparisonError("");
  }

  async function runSimulation() {
    if (selected.length === 0) {
      setError("Select at least one failed service.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const data = await apiRequest<SimulationResult>(
        "/disaster/simulate",
        {
          method: "POST",
          body: JSON.stringify({
            failed_services: selected,
          }),
        }
      );

      setResult(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to complete disaster simulation."
      );
    } finally {
      setLoading(false);
    }
  }

  function addScenario(type: "service_failure" | "regional_outage") {
    const normalizedName = scenarioName.trim();

    if (!normalizedName) {
      setComparisonError("Enter a name for this scenario.");
      return;
    }

    if (
      scenarioDrafts.some(
        (scenario) =>
          scenario.name.toLowerCase() === normalizedName.toLowerCase()
      )
    ) {
      setComparisonError("Scenario names must be unique.");
      return;
    }

    if (scenarioDrafts.length >= 10) {
      setComparisonError("You can compare at most 10 scenarios.");
      return;
    }

    if (type === "service_failure" && selected.length === 0) {
      setComparisonError("Select at least one failed service.");
      return;
    }

    if (type === "regional_outage" && !selectedRegionId) {
      setComparisonError("Select a region for the outage scenario.");
      return;
    }

    const draft: ScenarioDraft =
      type === "service_failure"
        ? {
            id: `${Date.now()}-${scenarioDrafts.length}`,
            name: normalizedName,
            scenario_type: type,
            failed_services: [...selected],
          }
        : {
            id: `${Date.now()}-${scenarioDrafts.length}`,
            name: normalizedName,
            scenario_type: type,
            region_id: selectedRegionId,
          };

    setScenarioDrafts((current) => [...current, draft]);
    setScenarioName("");
    setComparisonResult(null);
    setComparisonError("");
  }

  function removeScenario(id: string) {
    setScenarioDrafts((current) =>
      current.filter((scenario) => scenario.id !== id)
    );

    setComparisonResult(null);
    setComparisonError("");
  }

  async function compareScenarios() {
    if (scenarioDrafts.length < 2) {
      setComparisonError("Add at least two scenarios before comparing.");
      return;
    }

    setComparing(true);
    setComparisonError("");
    setComparisonResult(null);

    try {
      const data = await apiRequest<ScenarioComparisonResponse>(
        "/disaster/compare",
        {
          method: "POST",
          body: JSON.stringify({
            scenarios: scenarioDrafts.map((scenario) =>
              scenario.scenario_type === "service_failure"
                ? {
                    name: scenario.name,
                    failed_services: scenario.failed_services,
                  }
                : {
                    name: scenario.name,
                    region_id: scenario.region_id,
                  }
            ),
          }),
        }
      );

      setComparisonResult(data);
    } catch (err) {
      setComparisonError(
        err instanceof Error
          ? err.message
          : "Unable to compare disaster scenarios."
      );
    } finally {
      setComparing(false);
    }
  }

  function getRegionName(regionId: string | null): string {
    if (!regionId) return "â€”";

    const region = regions.find((item) => item.id === regionId);

    return region
      ? `${region.name} (${region.code})`
      : regionId;
  }

  const comparison = comparisonResult?.comparison;

  return (
    <section
      className="disaster-panel"
      style={{ display: "grid", gap: 20 }}
    >
      <div className="page-heading">
        <div>
          <span className="eyebrow">RESILIENCE LAB</span>
          <h1>Disaster Scenario Simulation</h1>
          <p className="subtitle">
            Explore service failures, regional outages, dependency impact,
            and recommended recovery order using your tenant inventory.
          </p>
        </div>

        <span className="status-badge">SIMULATION ONLY</span>
      </div>

      <div className="panel">
        <div className="panel-heading">
          <div>
            <h2>Select Failed Services</h2>
            <p>
              Choose one or more services to model an outage scenario.
            </p>
          </div>

          <span className="count-badge">
            {selected.length} SELECTED
          </span>
        </div>

        {loadingServices ? (
          <div className="empty-state">
            <strong>Loading service inventory</strong>
            <p>Retrieving services registered in your tenant.</p>
          </div>
        ) : inventoryError ? (
          <div className="error-message" role="alert">
            <strong>Service inventory unavailable</strong>
            <p>{inventoryError}</p>
          </div>
        ) : services.length === 0 ? (
          <div className="empty-state">
            <strong>No services registered</strong>
            <p>
              Add services in Service Inventory before running a simulation.
            </p>
          </div>
        ) : (
          <>
            <div
              className="metric-grid"
              style={{
                gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
                marginBottom: 18,
              }}
            >
              {services.map((service) => {
                const isSelected = selected.includes(service.name);

                return (
                  <label
                    key={service.id}
                    className="service-card"
                    style={{
                      display: "flex",
                      alignItems: "flex-start",
                      gap: 12,
                      cursor:
                        loading || comparing
                          ? "not-allowed"
                          : "pointer",
                      borderColor: isSelected ? "#7796f5" : undefined,
                      background: isSelected ? "#172844" : undefined,
                      opacity: loading || comparing ? 0.75 : 1,
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={isSelected}
                      disabled={loading || comparing}
                      onChange={() => toggleService(service.name)}
                      style={{
                        width: 17,
                        height: 17,
                        flex: "0 0 auto",
                        marginTop: 2,
                        accentColor: "#7796f5",
                      }}
                    />

                    <span
                      style={{
                        display: "grid",
                        gap: 9,
                        minWidth: 0,
                      }}
                    >
                      <strong style={{ overflowWrap: "anywhere" }}>
                        {service.name}
                      </strong>

                      <span className="metric-note">
                        Configured status: {formatLabel(service.status)}
                      </span>

                      <span
                        style={{
                          color: getCriticalityColor(
                            service.criticality_score
                          ),
                          fontSize: 11,
                          fontWeight: 700,
                        }}
                      >
                        Criticality: {service.criticality_score}/100
                      </span>
                    </span>
                  </label>
                );
              })}
            </div>

            <div className="card-actions">
              <button
                type="button"
                className="primary"
                onClick={() => void runSimulation()}
                disabled={
                  loading ||
                  comparing ||
                  selected.length === 0
                }
              >
                {loading ? "Simulating..." : "Run Disaster Simulation"}
              </button>

              <button
                type="button"
                className="secondary"
                onClick={() => {
                  setSelected([]);
                  setResult(null);
                  setError("");
                }}
                disabled={
                  loading ||
                  comparing ||
                  selected.length === 0
                }
              >
                Clear Selection
              </button>

              <span className="metric-note">
                {selected.length} of {services.length} services selected
              </span>
            </div>
          </>
        )}

        {error && (
          <div className="error-message" role="alert">
            {error}
          </div>
        )}
      </div>

      <div className="panel">
        <div className="panel-heading">
          <div>
            <h2>Multi-Scenario Comparison</h2>
            <p>
              Compare service failures and regional outages against the same
              tenant inventory.
            </p>
          </div>

          <span className="count-badge">
            {scenarioDrafts.length} / 10 SCENARIOS
          </span>
        </div>

        <label
          style={{
            display: "grid",
            gap: 8,
            maxWidth: 520,
          }}
        >
          <span className="metric-label">SCENARIO NAME</span>

          <input
            type="text"
            value={scenarioName}
            maxLength={100}
            placeholder="e.g. Primary Region Outage"
            onChange={(event) => setScenarioName(event.target.value)}
            disabled={comparing || scenarioDrafts.length >= 10}
            style={{
              width: "100%",
              minHeight: 42,
              padding: "10px 12px",
              borderRadius: 8,
              border: "1px solid var(--border-color, #334155)",
              background: "var(--surface-secondary, #111827)",
              color: "inherit",
            }}
          />
        </label>

        <div
          className="content-grid"
          style={{
            marginTop: 16,
            alignItems: "stretch",
          }}
        >
          <div
            style={{
              border: "1px solid var(--border-color, #334155)",
              borderRadius: 10,
              padding: 16,
              display: "grid",
              gap: 12,
              alignContent: "start",
            }}
          >
            <div>
              <h3 style={{ marginTop: 0 }}>
                Service Failure Scenario
              </h3>

              <p className="metric-note">
                Uses the currently selected failed services.
              </p>
            </div>

            <div className="affected-list">
              {selected.length > 0 ? (
                selected.map((service) => (
                  <span
                    className="affected-service"
                    key={service}
                  >
                    {service}
                  </span>
                ))
              ) : (
                <span className="metric-note">
                  No services selected.
                </span>
              )}
            </div>

            <button
              type="button"
              className="secondary"
              onClick={() => addScenario("service_failure")}
              disabled={
                comparing ||
                loading ||
                loadingServices ||
                selected.length === 0 ||
                scenarioDrafts.length >= 10
              }
            >
              Add Service Failure
            </button>
          </div>

          <div
            style={{
              border: "1px solid var(--border-color, #334155)",
              borderRadius: 10,
              padding: 16,
              display: "grid",
              gap: 12,
              alignContent: "start",
            }}
          >
            <div>
              <h3 style={{ marginTop: 0 }}>
                Regional Outage Scenario
              </h3>

              <p className="metric-note">
                Select a tenant-owned region to simulate a regional outage.
              </p>
            </div>

            {loadingRegions ? (
              <div className="empty-state">
                Loading tenant regions...
              </div>
            ) : regionError ? (
              <div className="error-message" role="alert">
                {regionError}
              </div>
            ) : regions.length === 0 ? (
              <div className="empty-state">
                <strong>No regions registered</strong>
                <p>
                  Create a region in Region Management before adding a
                  regional outage scenario.
                </p>
              </div>
            ) : (
              <>
                <select
                  value={selectedRegionId}
                  onChange={(event) =>
                    setSelectedRegionId(event.target.value)
                  }
                  disabled={comparing}
                  style={{
                    width: "100%",
                    minHeight: 42,
                    padding: "10px 12px",
                    borderRadius: 8,
                    border: "1px solid var(--border-color, #334155)",
                    background: "var(--surface-secondary, #111827)",
                    color: "inherit",
                  }}
                >
                  {regions.map((region) => (
                    <option
                      key={region.id}
                      value={region.id}
                    >
                      {region.name} ({region.code})
                    </option>
                  ))}
                </select>

                {selectedRegionId && (
                  <div className="metric-note">
                    {(() => {
                      const region = regions.find(
                        (item) => item.id === selectedRegionId
                      );

                      if (!region) return null;

                      return (
                        <>
                          <div>
                            Status: {formatLabel(region.status)}
                          </div>

                          <div>
                            Recovery mode:{" "}
                            {formatLabel(region.recovery_mode)}
                          </div>

                          {region.cloud_provider && (
                            <div>
                              Provider: {region.cloud_provider}
                            </div>
                          )}

                          {region.location && (
                            <div>
                              Location: {region.location}
                            </div>
                          )}
                        </>
                      );
                    })()}
                  </div>
                )}

                <button
                  type="button"
                  className="secondary"
                  onClick={() => addScenario("regional_outage")}
                  disabled={
                    comparing ||
                    loadingRegions ||
                    !selectedRegionId ||
                    scenarioDrafts.length >= 10
                  }
                >
                  Add Regional Outage
                </button>
              </>
            )}
          </div>
        </div>

        <p
          className="metric-note"
          style={{ marginTop: 12 }}
        >
          Each scenario is saved independently. You can combine service
          failure scenarios and regional outages in one comparison.
        </p>

        {scenarioDrafts.length === 0 ? (
          <div
            className="empty-state"
            style={{ marginTop: 16 }}
          >
            <strong>No scenarios added yet</strong>
            <p>Add at least two scenarios to enable comparison.</p>
          </div>
        ) : (
          <div
            style={{
              display: "grid",
              gap: 10,
              marginTop: 16,
            }}
          >
            {scenarioDrafts.map((scenario, index) => {
              const region = scenario.region_id
                ? regions.find(
                    (item) => item.id === scenario.region_id
                  )
                : null;

              return (
                <article
                  key={scenario.id}
                  className="recovery-item"
                  style={{
                    alignItems: "flex-start",
                    border: "1px solid var(--border-color, #334155)",
                    borderRadius: 10,
                    padding: 14,
                  }}
                >
                  <span className="priority">
                    {index + 1}
                  </span>

                  <div
                    style={{
                      minWidth: 0,
                      flex: 1,
                    }}
                  >
                    <strong>{scenario.name}</strong>

                    <p>
                      {scenario.scenario_type === "service_failure"
                        ? scenario.failed_services?.join(", ")
                        : region
                          ? `${region.name} (${region.code})`
                          : scenario.region_id}
                    </p>

                    <span className="metric-note">
                      {scenario.scenario_type === "service_failure"
                        ? "SERVICE FAILURE"
                        : "REGIONAL OUTAGE"}
                    </span>
                  </div>

                  <button
                    type="button"
                    className="secondary"
                    onClick={() => removeScenario(scenario.id)}
                    disabled={comparing}
                  >
                    Remove
                  </button>
                </article>
              );
            })}
          </div>
        )}

        <div
          className="card-actions"
          style={{ marginTop: 18 }}
        >
          <button
            type="button"
            className="primary"
            onClick={() => void compareScenarios()}
            disabled={
              comparing ||
              loading ||
              scenarioDrafts.length < 2
            }
          >
            {comparing ? "Comparing..." : "Compare Scenarios"}
          </button>

          <button
            type="button"
            className="secondary"
            onClick={() => {
              setScenarioDrafts([]);
              setComparisonResult(null);
              setComparisonError("");
            }}
            disabled={
              comparing ||
              scenarioDrafts.length === 0
            }
          >
            Clear Scenarios
          </button>
        </div>

        {comparisonError && (
          <div className="error-message" role="alert">
            {comparisonError}
          </div>
        )}

        {comparing && (
          <div className="info-message" role="status">
            Comparing service and regional outage scenarios...
          </div>
        )}
      </div>

      {comparisonResult && comparison && (
        <>
          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>Scenario Comparison Results</h2>
                <p>
                  Comparable impact and configured RTO/RPO target-pressure
                  metrics returned by the disaster simulation API.
                </p>
              </div>

              <span className="status-badge">
                {formatLabel(comparisonResult.status)}
              </span>
            </div>

            <div
              className="metric-grid"
              style={{
                gridTemplateColumns:
                  "repeat(auto-fit, minmax(150px, 1fr))",
                marginBottom: 0,
              }}
            >
              <div className="metric-card">
                <span className="metric-label">
                  TOTAL SCENARIOS
                </span>
                <strong>{comparison.scenario_count}</strong>
              </div>

              <div className="metric-card">
                <span className="metric-label">
                  VALID SCENARIOS
                </span>
                <strong>{comparison.valid_scenario_count}</strong>
              </div>

              <div className="metric-card">
                <span className="metric-label">
                  INVALID SCENARIOS
                </span>
                <strong>{comparison.invalid_scenario_count}</strong>
              </div>
            </div>
          </div>

          {comparison.comparison_available && (
            <>
              <div className="content-grid">
                <div className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Highest Service Impact</h2>
                      <p>
                        Scenario with the largest affected-service count.
                      </p>
                    </div>
                  </div>

                  <strong style={{ fontSize: 20 }}>
                    {comparison.highest_service_impact_scenario ?? "â€”"}
                  </strong>

                  <p className="metric-note">
                    {comparison.highest_service_impact_count ?? "â€”"}
                    {" "}affected services
                  </p>
                </div>

                <div className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Most Recovery Steps</h2>
                      <p>
                        Scenario with the largest returned recovery sequence.
                      </p>
                    </div>
                  </div>

                  <strong style={{ fontSize: 20 }}>
                    {comparison.most_recovery_steps_scenario ?? "â€”"}
                  </strong>

                  <p className="metric-note">
                    {comparison.most_recovery_steps ?? "â€”"}
                    {" "}recovery steps
                  </p>
                </div>

                <div className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Highest Cross-Region Impact</h2>
                      <p>
                        Regional outage with the largest cross-region
                        affected-service count.
                      </p>
                    </div>
                  </div>

                  <strong style={{ fontSize: 20 }}>
                    {comparison.highest_cross_region_impact_scenario ??
                      "Not applicable"}
                  </strong>

                  <p className="metric-note">
                    {comparison.highest_cross_region_impact_count ?? "â€”"}{" "}
                    cross-region affected services
                  </p>
                </div>
              </div>

              <div className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Highest Target Pressure</h2>
                    <p>
                      Scenario with the highest configured RTO/RPO target
                      urgency among assessed services.
                    </p>
                  </div>

                  <span className="count-badge">
                    CONFIGURED TARGETS
                  </span>
                </div>

                <strong
                  style={{
                    fontSize: 26,
                    color: getPressureColor(
                      comparison.highest_target_pressure_score
                    ),
                  }}
                >
                  {formatScore(
                    comparison.highest_target_pressure_score
                  )}
                </strong>

                <p className="metric-note">
                  {comparison.highest_target_pressure_scenario ??
                    "No target-pressure data"}
                </p>

                <p className="metric-note" style={{ marginBottom: 0 }}>
                  Method:{" "}
                  {comparison.target_pressure_method ??
                    "Configured RTO/RPO objectives"}.
                  This score represents configured target urgency, not
                  measured recovery performance or an actual RTO/RPO breach.
                </p>
              </div>

              <div className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Scenario Metrics</h2>
                    <p>
                      Side-by-side comparison of service impact, regional
                      impact, recovery order, and target pressure.
                    </p>
                  </div>

                  <span className="count-badge">
                    {comparison.scenarios.length} RESULTS
                  </span>
                </div>

                <div className="table-wrapper">
                  <table>
                    <thead>
                      <tr>
                        <th>SCENARIO</th>
                        <th>TYPE</th>
                        <th>REGION</th>
                        <th>FAILED</th>
                        <th>AFFECTED</th>
                        <th>REGIONS</th>
                        <th>FAILED REGION</th>
                        <th>CROSS-REGION</th>
                        <th>UNASSIGNED</th>
                        <th>RECOVERY STEPS</th>
                        <th>AVG PRESSURE</th>
                        <th>MAX PRESSURE</th>
                        <th>REGION ASSESSMENTS</th>
                        <th>AVG REGION PRIORITY</th>
                        <th>MAX REGION PRIORITY</th>
                        <th>HIGH</th>
                        <th>ELEVATED</th>
                        <th>CYCLE</th>
                        <th>BLOCKED</th>
                      </tr>
                    </thead>

                    <tbody>
                      {comparison.scenarios.map((scenario) => (
                        <tr key={scenario.name}>
                          <td>
                            <strong>{scenario.name}</strong>
                          </td>

                          <td>
                            {formatLabel(scenario.scenario_type)}
                          </td>

                          <td>
                            {getRegionName(scenario.region_id)}
                          </td>

                          <td>{scenario.failed_service_count}</td>
                          <td>{scenario.affected_service_count}</td>
                          <td>{scenario.impacted_region_count}</td>
                          <td>{scenario.failed_region_service_count}</td>

                          <td>
                            {scenario.cross_region_count_applicable
                              ? scenario.cross_region_affected_count
                              : "N/A"}
                          </td>

                          <td>
                            {scenario.unassigned_affected_service_count}
                          </td>

                          <td>{scenario.recovery_step_count}</td>

                          <td
                            style={{
                              color: getPressureColor(
                                scenario.target_pressure_average_score
                              ),
                              fontWeight: 700,
                            }}
                          >
                            {formatScore(
                              scenario.target_pressure_average_score
                            )}
                          </td>

                          <td
                            style={{
                              color: getPressureColor(
                                scenario.target_pressure_highest_score
                              ),
                              fontWeight: 700,
                            }}
                          >
                            {formatScore(
                              scenario.target_pressure_highest_score
                            )}
                          </td>

                          <td>
                            {scenario.regional_priority_assessment_count ?? "—"}
                          </td>
                          <td>{formatScore(scenario.regional_priority_average_score)}</td>
                          <td>{formatScore(scenario.regional_priority_highest_score)}</td>
                          <td>
                            {scenario.target_pressure_high_count ?? "—"}
                          </td>

                          <td>
                            {scenario.target_pressure_elevated_count ?? "â€”"}
                          </td>

                          <td>
                            {scenario.cycle_detected ? "YES" : "NO"}
                          </td>

                          <td>
                            {scenario.recovery_blocked ? "YES" : "NO"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <p className="metric-note" style={{ marginBottom: 0 }}>
                  Target-pressure assessment count is based on services for
                  which the API returned a valid target-pressure score.
                  Scenarios without assessment data display a dash.
                </p>
              </div>

              {comparison.scenarios_with_blocked_recovery_order &&
                comparison.scenarios_with_blocked_recovery_order.length >
                  0 && (
                  <div className="error-message" role="alert">
                    <strong>
                      Recovery ordering requires attention
                    </strong>

                    <p>
                      Blocked scenarios:{" "}
                      {comparison.scenarios_with_blocked_recovery_order.join(
                        ", "
                      )}
                    </p>

                    <p>
                      Review dependency cycles before treating the suggested
                      recovery order as usable.
                    </p>
                  </div>
                )}
            </>
          )}

          <div className="info-message">
            <strong>Comparison scope and limitations</strong>

            <p>
              This comparison uses configured tenant service inventory,
              dependency records, and region assignments. Target-pressure
              scores are derived from configured RTO/RPO objectives where
              assessment data is available. They are not measured recovery
              results or proof of objective compliance.
            </p>

            {comparison.limitations &&
              comparison.limitations.length > 0 && (
                <ul>
                  {comparison.limitations.map((limitation, index) => (
                    <li key={`${index}-${limitation}`}>
                      {limitation}
                    </li>
                  ))}
                </ul>
              )}

            <p style={{ marginBottom: 0 }}>
              Execution mode: {formatLabel(comparisonResult.execution_mode)}
              {" Â· "}
              Infrastructure modified:{" "}
              {comparisonResult.infrastructure_modified ? "YES" : "NO"}
              {" Â· "}
              Failover executed:{" "}
              {comparisonResult.failover_executed ? "YES" : "NO"}
              {" Â· "}
              Recovery executed:{" "}
              {comparisonResult.recovery_executed ? "YES" : "NO"}
            </p>
          </div>
        </>
      )}

      {loading && (
        <div className="info-message" role="status">
          Analyzing configured service dependencies and calculating
          the potential impact...
        </div>
      )}

      {result && (
        <>
          {(() => {
            const failedServices = getFailedServices(result);
            const affectedCount = getAffectedCount(result);
            const recoverySteps = getRecoverySteps(result);
            const impactRows = getImpactRows(result);

            return (
              <>
                <div className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Simulation Results</h2>
                      <p>
                        Dependency-based analysis of the selected failure
                        scenario.
                      </p>
                    </div>

                    <span className="status-badge">
                      {formatLabel(result.status)}
                    </span>
                  </div>

                  <div
                    className="metric-grid"
                    style={{
                      gridTemplateColumns:
                        "repeat(auto-fit, minmax(150px, 1fr))",
                      marginBottom: 0,
                    }}
                  >
                    <div className="metric-card">
                      <span className="metric-label">
                        FAILED SERVICES
                      </span>
                      <strong>{failedServices.length}</strong>
                    </div>

                    <div className="metric-card">
                      <span className="metric-label">
                        AFFECTED SERVICES
                      </span>
                      <strong>{affectedCount}</strong>
                    </div>

                    <div className="metric-card">
                      <span className="metric-label">
                        IMPACTED REGIONS
                      </span>
                      <strong>
                        {result.impacted_region_count ?? "â€”"}
                      </strong>
                    </div>

                    <div className="metric-card">
                      <span className="metric-label">
                        RECOVERY STEPS
                      </span>
                      <strong>
                        {result.total_recovery_steps ??
                          recoverySteps.length}
                      </strong>
                    </div>
                  </div>
                </div>

                <div className="content-grid">
                  <div className="panel">
                    <div className="panel-heading">
                      <div>
                        <h2>Failed Services</h2>
                        <p>
                          Services selected for this scenario.
                        </p>
                      </div>
                    </div>

                    <div className="affected-list">
                      {failedServices.length > 0 ? (
                        failedServices.map((service) => (
                          <span
                            className="affected-service"
                            key={service}
                          >
                            {service}
                          </span>
                        ))
                      ) : (
                        <span className="metric-note">
                          No failed services were returned.
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="panel">
                    <div className="panel-heading">
                      <div>
                        <h2>Potentially Affected Services</h2>
                        <p>
                          Downstream services identified by the dependency
                          map.
                        </p>
                      </div>
                    </div>

                    {(result.affected_services ?? []).length === 0 ? (
                      <div className="empty-state">
                        <strong>
                          No downstream impact identified
                        </strong>
                        <p>
                          No affected downstream services were found in the
                          configured dependency records.
                        </p>
                      </div>
                    ) : (
                      <div className="affected-list">
                        {result.affected_services?.map((service) => (
                          <span
                            className="affected-service"
                            key={service}
                          >
                            {service}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>

                <div className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Impact Analysis Details</h2>
                      <p>
                        Relationships identified by the configured
                        dependency map.
                      </p>
                    </div>

                    <span className="count-badge">
                      {impactRows.length} RECORDS
                    </span>
                  </div>

                  {impactRows.length === 0 ? (
                    <div className="empty-state">
                      <strong>No additional impact details</strong>
                      <p>
                        The simulation returned no downstream impact records.
                      </p>
                    </div>
                  ) : (
                    <div className="table-wrapper">
                      <table>
                        <thead>
                          <tr>
                            <th>FAILED SERVICE</th>
                            <th>AFFECTED SERVICE</th>
                            <th>DEPENDENCY DEPTH</th>
                            <th>IMPACT LEVEL</th>
                            <th>REGION</th>
                          </tr>
                        </thead>

                        <tbody>
                          {impactRows.map((detail, index) => (
                            <tr
                              key={`${detail.failed_service ?? "failure"}-${getAffectedServiceName(detail)}-${index}`}
                            >
                              <td>
                                {detail.failed_service ?? "â€”"}
                              </td>

                              <td>
                                {getAffectedServiceName(detail)}
                              </td>

                              <td>
                                {detail.dependency_depth ?? "â€”"}
                              </td>

                              <td>
                                <span className="status-badge">
                                  {formatLabel(detail.impact_level)}
                                </span>
                              </td>

                              <td>
                                {detail.region_name ?? "â€”"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Recommended Recovery Sequence</h2>
                      <p>
                        Suggested order based on dependency relationships.
                        This is not an execution queue.
                      </p>
                    </div>

                    <span className="count-badge">
                      {result.total_recovery_steps ??
                        recoverySteps.length} STEPS
                    </span>
                  </div>

                  {result.cycle_detected && (
                    <div
                      className="error-message"
                      role="alert"
                      style={{ marginBottom: 14 }}
                    >
                      <strong>
                        Dependency cycle detected
                      </strong>

                      <p>
                        The recovery order may be blocked. Review the
                        dependency relationships before using this plan.
                      </p>

                      {result.blocked_services &&
                        result.blocked_services.length > 0 && (
                          <p>
                            Blocked services:{" "}
                            {result.blocked_services.join(", ")}
                          </p>
                        )}
                    </div>
                  )}

                  {recoverySteps.length === 0 ? (
                    <div className="empty-state">
                      <strong>No recovery steps generated</strong>
                      <p>
                        The simulation did not return a recovery sequence.
                      </p>
                    </div>
                  ) : (
                    <div style={{ display: "grid", gap: 0 }}>
                      {recoverySteps.map((step, index) => (
                        <article
                          className="recovery-item"
                          key={`${step.step}-${step.service}-${index}`}
                          style={{ alignItems: "flex-start" }}
                        >
                          <span className="priority">
                            {step.step}
                          </span>

                          <div
                            style={{
                              minWidth: 0,
                              flex: 1,
                            }}
                          >
                            <strong>{step.service}</strong>
                            <p>{step.reason}</p>

                            <span className="metric-note">
                              Dependency depth: {step.recovery_depth}
                              {step.region_name
                                ? ` Â· Region: ${step.region_name}`
                                : ""}
                              {typeof step.priority_score === "number"
                                ? ` Â· Priority: ${step.priority_score.toFixed(1)}`
                                : ""}
                              {typeof step.target_pressure_score === "number"
                                ? ` Â· Target pressure: ${step.target_pressure_score.toFixed(1)}/100`
                                : ""}
                              {step.target_pressure_level
                                ? ` Â· Pressure level: ${formatLabel(step.target_pressure_level)}`
                                : ""}
                            </span>
                          </div>

                          <span className="status-badge">
                            STEP {step.step}
                          </span>
                        </article>
                      ))}
                    </div>
                  )}
                </div>

                <div className="info-message">
                  <strong>Simulation scope and limitations</strong>

                  <p>
                    This is a tenant-specific simulation using configured
                    service inventory, dependency records, and region
                    assignments. It does not represent live infrastructure
                    telemetry, execute failover, restore systems, or modify
                    production infrastructure.
                  </p>

                  <p style={{ marginBottom: 0 }}>
                    Execution mode:{" "}
                    {formatLabel(result.execution_mode)}
                  </p>
                </div>
              </>
            );
          })()}
        </>
      )}
    </section>
  );
}
