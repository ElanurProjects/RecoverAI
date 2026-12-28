
import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "./api";

type RegionNode = {
  region_id: string;
  region_name: string;
  region_code?: string | null;
  outbound_region_dependency_count?: number;
  inbound_region_dependency_count?: number;
  connected_regions?: string[];
  connected_region_count?: number;
};

type CycleAssessment = {
  cycle_detected?: boolean;
  service_count?: number;
  acyclic_service_count?: number;
  cycle_involved_service_count?: number;
  method?: string;
  interpretation?: string;
};

type ArchitecturePattern = {
  declared_architecture_pattern?: string;
  region_count?: number;
  recovery_mode_counts?: Record<string, number>;
  architecture_verified?: boolean;
  replication_verified?: boolean;
  traffic_distribution_verified?: boolean;
  failover_readiness_verified?: boolean;
  assessment_basis?: string;
};

type RegionalArchitecture = {
  status?: string;
  architecture_method?: string;
  region_count?: number;
  service_count?: number;
  assigned_service_count?: number;
  unassigned_service_count?: number;
  dependency_count?: number;
  cross_region_dependency_count?: number;
  cross_region_dependency_ratio_percent?: number;
  region_topology?: RegionNode[];
  dependency_cycle_assessment?: CycleAssessment;
  architecture_pattern_summary?: ArchitecturePattern;
  region_failure_scenarios?: Array<Record<string, unknown>>;
  critical_dependency_hubs?: Array<Record<string, unknown>>;
  cross_region_dependencies?: Array<Record<string, unknown>>;
  limitations?: string[];
  infrastructure_modified?: boolean;
  failover_executed?: boolean;
  failback_executed?: boolean;
};

const panelStyle: React.CSSProperties = {
  background: "#17243b",
  border: "1px solid #344765",
  borderRadius: 12,
  padding: 18,
};

const mutedStyle: React.CSSProperties = {
  color: "#a8b6cc",
  fontSize: 13,
};

function Metric({
  label,
  value,
}: {
  label: string;
  value: string | number;
}) {
  return (
    <div style={panelStyle}>
      <div style={mutedStyle}>{label}</div>
      <div style={{ fontSize: 26, fontWeight: 700, marginTop: 8 }}>
        {value}
      </div>
    </div>
  );
}

function readable(value: unknown): string {
  if (value === null || value === undefined || value === "") {
    return "Not specified";
  }
  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }
  if (typeof value === "object") {
    return JSON.stringify(value);
  }
  return String(value);
}

export default function RegionalArchitectureDashboard() {
  const [data, setData] = useState<RegionalArchitecture | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadArchitecture = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const result = await apiRequest<RegionalArchitecture>(
        "/regions/architecture",
      );
      setData(result);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load the regional architecture assessment.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadArchitecture();
  }, [loadArchitecture]);

  if (loading) {
    return (
      <div style={{ padding: 24 }}>
        Analyzing regional architecture...
      </div>
    );
  }

  if (error) {
    return (
      <div style={{ ...panelStyle, margin: 20 }}>
        <h2>Unable to load regional architecture assessment</h2>
        <p style={{ color: "#b91c1c" }}>{error}</p>
        <button onClick={() => void loadArchitecture()}>
          Try again
        </button>
      </div>
    );
  }

  if (!data) {
    return (
      <div style={{ padding: 24 }}>
        No assessment data is available.
      </div>
    );
  }

  const topology = data.region_topology ?? [];
  const cycles = data.dependency_cycle_assessment ?? {};
  const pattern = data.architecture_pattern_summary ?? {};
  const hubs = data.critical_dependency_hubs ?? [];
  const scenarios = data.region_failure_scenarios ?? [];
  const crossRegion = data.cross_region_dependencies ?? [];
  const limitations = data.limitations ?? [];

  return (
    <div style={{ padding: 24, display: "grid", gap: 20 }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div>
          <h1 style={{ margin: 0 }}>Regional Architecture Assessment</h1>
          <p style={mutedStyle}>
            Cross-region service dependencies and configured recovery models
          </p>
        </div>
        <button onClick={() => void loadArchitecture()}>
          Refresh
        </button>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
          gap: 12,
        }}
      >
        <Metric label="Regions" value={data.region_count ?? 0} />
        <Metric label="Services" value={data.service_count ?? 0} />
        <Metric
          label="Assigned services"
          value={data.assigned_service_count ?? 0}
        />
        <Metric
          label="Unassigned services"
          value={data.unassigned_service_count ?? 0}
        />
        <Metric
          label="Cross-region dependencies"
          value={data.cross_region_dependency_count ?? 0}
        />
        <Metric
          label="Cross-region dependency ratio"
          value={`${(data.cross_region_dependency_ratio_percent ?? 0).toFixed(1)}%`}
        />
      </div>

      <section style={panelStyle}>
        <h2>Regional Connectivity Map</h2>
        {topology.length === 0 ? (
          <p style={mutedStyle}>
            No regional connectivity data is available yet.
          </p>
        ) : (
          <div style={{ display: "grid", gap: 12 }}>
            {topology.map((region) => (
              <div
                key={region.region_id}
                style={{
                  border: "1px solid #344765",
                  borderRadius: 8,
                  padding: 14,
                }}
              >
                <strong>
                  {region.region_name}
                  {region.region_code ? ` (${region.region_code})` : ""}
                </strong>
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))",
                    gap: 8,
                    marginTop: 10,
                  }}
                >
                  <span style={mutedStyle}>
                    Outbound connections:{" "}
                    {region.outbound_region_dependency_count ?? 0}
                  </span>
                  <span style={mutedStyle}>
                    Inbound connections:{" "}
                    {region.inbound_region_dependency_count ?? 0}
                  </span>
                  <span style={mutedStyle}>
                    Connected regions: {region.connected_region_count ?? 0}
                  </span>
                </div>
                {region.connected_regions &&
                  region.connected_regions.length > 0 && (
                    <p style={{ marginBottom: 0, fontSize: 13 }}>
                      Connected regions: {region.connected_regions.join(", ")}
                    </p>
                  )}
              </div>
            ))}
          </div>
        )}
      </section>

      <section style={panelStyle}>
        <h2>Dependency Cycle Analysis</h2>
        <p>
          <strong>Status: </strong>
          <span style={{ color: cycles.cycle_detected ? "#b91c1c" : "#15803d" }}>
            {cycles.cycle_detected
              ? "Dependency cycle detected"
              : "No dependency cycle detected"}
          </span>
        </p>
        <p>Services analyzed: {cycles.service_count ?? 0}</p>
        <p>
          Services that can be topologically ordered:{" "}
          {cycles.acyclic_service_count ?? 0}
        </p>
        {cycles.interpretation && (
          <p style={mutedStyle}>{cycles.interpretation}</p>
        )}
      </section>

      <section style={panelStyle}>
        <h2>Declared Architecture Pattern</h2>
        <p>
          <strong>Pattern: </strong>
          {pattern.declared_architecture_pattern ?? "Not assessed"}
        </p>
        <p>
          <strong>Regions assessed: </strong>
          {pattern.region_count ?? 0}
        </p>
        <div style={{ display: "grid", gap: 8 }}>
          {Object.entries(pattern.recovery_mode_counts ?? {}).map(
            ([mode, count]) => (
              <div key={mode}>
                {mode}: <strong>{count}</strong>
              </div>
            ),
          )}
        </div>
        <p style={{ color: "#b45309", marginBottom: 0 }}>
          This assessment does not verify the underlying infrastructure,
          replication, traffic distribution, or failover readiness.
        </p>
      </section>

      <section style={panelStyle}>
        <h2>Potential Critical Dependency Hubs</h2>
        {hubs.length === 0 ? (
          <p style={mutedStyle}>
            No critical dependency hub records are available.
          </p>
        ) : (
          <ul>
            {hubs.map((hub, index) => (
              <li key={index} style={{ marginBottom: 8 }}>
                <strong>
                  {readable(hub.service_name ?? hub.name ?? hub.service_id)}
                </strong>
                {" â€” "}
                Dependent services:{" "}
                {readable(
                  hub.dependent_service_count ??
                    hub.dependent_count ??
                    hub.fan_out,
                )}
              </li>
            ))}
          </ul>
        )}
        <p style={mutedStyle}>
          These are potential single points of failure identified from the
          dependency graph. Actual redundancy must be verified separately.
        </p>
      </section>

      <section style={panelStyle}>
        <h2>Regional Failure Scenarios</h2>
        {scenarios.length === 0 ? (
          <p style={mutedStyle}>
            No regional failure scenario data is available yet.
          </p>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr>
                  <th style={{ textAlign: "left", padding: 8 }}>Region</th>
                  <th style={{ textAlign: "left", padding: 8 }}>
                    Affected services
                  </th>
                  <th style={{ textAlign: "left", padding: 8 }}>
                    Impact on other regions
                  </th>
                </tr>
              </thead>
              <tbody>
                {scenarios.map((scenario, index) => (
                  <tr key={index}>
                    <td style={{ padding: 8 }}>
                      {readable(
                        scenario.region_name ?? scenario.region_id,
                      )}
                    </td>
                    <td style={{ padding: 8 }}>
                      {readable(
                        scenario.affected_service_count ??
                          scenario.impacted_service_count,
                      )}
                    </td>
                    <td style={{ padding: 8 }}>
                      {readable(
                        scenario.cross_region_impact_count ??
                          scenario.cross_region_affected_service_count,
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section style={panelStyle}>
        <h2>Cross-Region Dependencies</h2>
        {crossRegion.length === 0 ? (
          <p style={mutedStyle}>
            No cross-region dependency records are available.
          </p>
        ) : (
          <ul>
            {crossRegion.map((edge, index) => (
              <li key={index} style={{ marginBottom: 8 }}>
                {readable(edge.dependency_service_name ?? edge.dependency_service_id)}
                {" â†’ "}
                {readable(edge.dependent_service_name ?? edge.dependent_service_id)}
                <span style={mutedStyle}>
                  {" "}
                  ({readable(edge.dependency_region_name)} â†’{" "}
                  {readable(edge.dependent_region_name)})
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section style={panelStyle}>
        <h2>Assessment Limitations</h2>
        <ul>
          {limitations.map((limitation, index) => (
            <li key={index} style={{ marginBottom: 6 }}>
              {limitation}
            </li>
          ))}
        </ul>
        <p style={{ color: "#b45309", fontWeight: 600 }}>
          This page provides analysis and decision support. It does not
          perform failover, failback, or recovery operations on real
          infrastructure.
        </p>
      </section>
    </div>
  );
}

