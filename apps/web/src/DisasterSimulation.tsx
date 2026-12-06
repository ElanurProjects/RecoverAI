
import { useEffect, useState } from "react";
import { apiRequest } from "./api";
import "./DisasterSimulation.css";

type Service = {
  id: string;
  name: string;
  status: string;
  criticality_score: number;
};

type SimulationResult = {
  scenario: string;
  failed_services: string[];
  affected_services: string[];
  affected_count: number;
  impact_details: {
    failed_service: string;
    affected_service: string;
    dependency_depth: number;
    impact_level: string;
  }[];
  recovery_sequence: {
    step: number;
    service: string;
    recovery_depth: number;
    reason: string;
  }[];
  total_recovery_steps: number;
  status: string;
  execution_mode: string;
};

function formatLabel(value: string): string {
  return value.replaceAll("_", " ").toUpperCase();
}

function getCriticalityColor(score: number): string {
  if (score >= 80) return "#ff7488";
  if (score >= 60) return "#f0bc62";
  if (score >= 40) return "#7796f5";
  return "#42d69b";
}

export default function DisasterSimulation() {
  const [services, setServices] = useState<Service[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [result, setResult] = useState<SimulationResult | null>(null);

  const [loadingServices, setLoadingServices] = useState(true);
  const [loading, setLoading] = useState(false);

  const [error, setError] = useState("");
  const [inventoryError, setInventoryError] = useState("");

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
        if (active) {
          setLoadingServices(false);
        }
      }
    }

    void loadServices();

    return () => {
      active = false;
    };
  }, []);

  function toggleService(service: string) {
    setSelected((current) => {
      const next = current.includes(service)
        ? current.filter((item) => item !== service)
        : [...current, service];

      return next;
    });

    setResult(null);
    setError("");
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

  return (
    <section className="disaster-panel" style={{ display: "grid", gap: 20 }}>
      <div className="page-heading">
        <div>
          <span className="eyebrow">RESILIENCE LAB</span>
          <h1>Disaster Scenario Simulation</h1>
          <p className="subtitle">
            Explore service failure scenarios, dependency impact, and
            recommended recovery order using your tenant inventory.
          </p>
        </div>

        <span className="status-badge">
          SIMULATION ONLY
        </span>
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
                      cursor: loading ? "not-allowed" : "pointer",
                      borderColor: isSelected ? "#7796f5" : undefined,
                      background: isSelected ? "#172844" : undefined,
                      opacity: loading ? 0.75 : 1,
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={isSelected}
                      disabled={loading}
                      onChange={() => toggleService(service.name)}
                      style={{
                        width: 17,
                        height: 17,
                        flex: "0 0 auto",
                        marginTop: 2,
                        accentColor: "#7796f5",
                      }}
                    />

                    <span style={{ display: "grid", gap: 9, minWidth: 0 }}>
                      <strong style={{ overflowWrap: "anywhere" }}>
                        {service.name}
                      </strong>

                      <span className="metric-note">
                        Configured status: {formatLabel(service.status)}
                      </span>

                      <span
                        style={{
                          color: getCriticalityColor(service.criticality_score),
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
                disabled={loading || selected.length === 0}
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
                disabled={loading || selected.length === 0}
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

      {loading && (
        <div className="info-message" role="status">
          Analyzing configured service dependencies and calculating
          the potential impact...
        </div>
      )}

      {result && (
        <>
          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>Simulation Results</h2>
                <p>
                  Dependency-based analysis of the selected failure scenario.
                </p>
              </div>

              <span className="status-badge">
                {formatLabel(result.status)}
              </span>
            </div>

            <div
              className="metric-grid"
              style={{
                gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
                marginBottom: 0,
              }}
            >
              <div className="metric-card">
                <span className="metric-label">FAILED SERVICES</span>
                <strong>{result.failed_services.length}</strong>
              </div>

              <div className="metric-card">
                <span className="metric-label">AFFECTED SERVICES</span>
                <strong>{result.affected_count}</strong>
              </div>

              <div className="metric-card">
                <span className="metric-label">RECOVERY STEPS</span>
                <strong>{result.total_recovery_steps}</strong>
              </div>
            </div>
          </div>

          <div className="content-grid">
            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h2>Failed Services</h2>
                  <p>Services selected for this scenario.</p>
                </div>
              </div>

              <div className="affected-list">
                {result.failed_services.map((service) => (
                  <span
                    className="affected-service"
                    key={service}
                  >
                    {service}
                  </span>
                ))}
              </div>
            </div>

            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h2>Potentially Affected Services</h2>
                  <p>Downstream services identified by the dependency map.</p>
                </div>
              </div>

              {result.affected_services.length === 0 ? (
                <div className="empty-state">
                  <strong>No downstream impact identified</strong>
                  <p>
                    No affected downstream services were found in the
                    configured dependency records.
                  </p>
                </div>
              ) : (
                <div className="affected-list">
                  {result.affected_services.map((service) => (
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
                  Relationships identified by the configured dependency map.
                </p>
              </div>
              <span className="count-badge">
                {result.impact_details.length} RECORDS
              </span>
            </div>

            {result.impact_details.length === 0 ? (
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
                    </tr>
                  </thead>
                  <tbody>
                    {result.impact_details.map((detail, index) => (
                      <tr
                        key={`${detail.failed_service}-${detail.affected_service}-${index}`}
                      >
                        <td>{detail.failed_service}</td>
                        <td>{detail.affected_service}</td>
                        <td>{detail.dependency_depth}</td>
                        <td>
                          <span className="status-badge">
                            {formatLabel(detail.impact_level)}
                          </span>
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
                  Suggested order based on dependency depth. This is not an
                  execution queue.
                </p>
              </div>

              <span className="count-badge">
                {result.total_recovery_steps} STEPS
              </span>
            </div>

            {result.recovery_sequence.length === 0 ? (
              <div className="empty-state">
                <strong>No recovery steps generated</strong>
                <p>
                  The simulation did not return a recovery sequence.
                </p>
              </div>
            ) : (
              <div style={{ display: "grid", gap: 0 }}>
                {result.recovery_sequence.map((step) => (
                  <article
                    className="recovery-item"
                    key={`${step.step}-${step.service}`}
                    style={{ alignItems: "flex-start" }}
                  >
                    <span className="priority">
                      {step.step}
                    </span>

                    <div style={{ minWidth: 0, flex: 1 }}>
                      <strong>{step.service}</strong>
                      <p>{step.reason}</p>
                      <span className="metric-note">
                        Dependency depth: {step.recovery_depth}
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
              This is a tenant-specific, dependency-based simulation using
              configured service inventory and dependency records. It does
              not represent live infrastructure telemetry, execute failover,
              restore systems, or modify production infrastructure.
            </p>
            <p style={{ marginBottom: 0 }}>
              Execution mode: {formatLabel(result.execution_mode)}
            </p>
          </div>
        </>
      )}
    </section>
  );
}
