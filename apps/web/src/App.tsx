
import { useEffect, useState } from "react";
import type { CSSProperties, FormEvent } from "react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000";
const TENANT_ID = "customer-alpha";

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
  factor_scores: Record<string, number>;
  weighted_contributions: Record<string, number>;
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
};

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

function App() {
  const [activePage, setActivePage] = useState("Overview");
  const [data, setData] = useState<IncidentDetails[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formMessage, setFormMessage] = useState("");
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);

  const [newIncident, setNewIncident] = useState<NewIncident>({
    title: "",
    description: "",
    severity: "high",
    affected_services: "postgresql, customer-api",
    rto_minutes: 60,
    rpo_minutes: 15,
  });

  async function loadDashboard() {
    try {
      setLoading(true);
      setError("");

      const response = await fetch(
        `${API_URL}/incidents?tenant_id=${TENANT_ID}`
      );

      if (!response.ok) {
        throw new Error("Incident verileri alınamadı.");
      }

      const incidents: Incident[] = await response.json();

      const details = await Promise.all(
        incidents.map(async (incident) => {
          const [riskResponse, recoveryResponse] = await Promise.all([
            fetch(
              `${API_URL}/incidents/${incident.id}/risk?tenant_id=${TENANT_ID}`
            ),
            fetch(
              `${API_URL}/incidents/${incident.id}/recovery?tenant_id=${TENANT_ID}`
            ),
          ]);

          if (!riskResponse.ok || !recoveryResponse.ok) {
            throw new Error("Risk veya recovery verisi alınamadı.");
          }

          const risk: Risk = await riskResponse.json();
          const recovery: Recovery = await recoveryResponse.json();

          return { incident, risk, recovery };
        })
      );

      setData(details);

      setSelectedIncidentId((previous) => {
        if (previous && details.some((item) => item.incident.id === previous)) {
          return previous;
        }
        return details[0]?.incident.id ?? null;
      });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Beklenmeyen bir hata oluştu."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  async function createIncident(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    try {
      setSaving(true);
      setFormMessage("");
      setError("");

      const payload = {
        tenant_id: TENANT_ID,
        title: newIncident.title.trim(),
        description: newIncident.description.trim(),
        severity: newIncident.severity,
        affected_services: newIncident.affected_services
          .split(",")
          .map((service) => service.trim())
          .filter(Boolean),
        rto_minutes: Number(newIncident.rto_minutes),
        rpo_minutes: Number(newIncident.rpo_minutes),
      };

      if (
        !payload.title ||
        !payload.description ||
        payload.affected_services.length === 0
      ) {
        throw new Error("Lütfen tüm alanları doğru şekilde doldur.");
      }

      const response = await fetch(`${API_URL}/incidents`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const errorBody = await response.json().catch(() => null);
        throw new Error(
          errorBody?.detail
            ? JSON.stringify(errorBody.detail)
            : "Incident kaydedilemedi."
        );
      }

      const createdIncident: Incident = await response.json();

      setSelectedIncidentId(createdIncident.id);
      setFormMessage("Incident başarıyla oluşturuldu!");

      setNewIncident({
        title: "",
        description: "",
        severity: "high",
        affected_services: "postgresql, customer-api",
        rto_minutes: 60,
        rpo_minutes: 15,
      });

      await loadDashboard();
      setShowCreateForm(false);
    } catch (err) {
      setFormMessage(
        err instanceof Error ? err.message : "Kayıt sırasında hata oluştu."
      );
    } finally {
      setSaving(false);
    }
  }

  const selectedIncident = data.find(
    (item) => item.incident.id === selectedIncidentId
  );

  const totalIncidents = data.length;

  const criticalIncidents = data.filter(
    (item) => item.incident.severity === "critical"
  ).length;

  const maximumRisk = data.length
    ? Math.max(...data.map((item) => item.risk.risk_score))
    : 0;

  const recommendations =
    selectedIncident?.recovery.recommendations ?? [];

  const menuItems = [
    "Overview",
    "Incidents",
    "Risk Intelligence",
    "Recovery Plans",
  ];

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

  const factorLabels: Record<string, string> = {
    severity: "Incident Severity",
    service_impact: "Service Impact",
    rto_pressure: "RTO Pressure",
    rpo_pressure: "RPO Pressure",
  };

  function formatDate(date: string) {
    return new Date(date).toLocaleString("en-GB", {
      dateStyle: "medium",
      timeStyle: "short",
    });
  }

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

        <nav>
          {menuItems.map((item) => (
            <button
              key={item}
              className={activePage === item ? "menu-item active" : "menu-item"}
              onClick={() => setActivePage(item)}
            >
              {item === "Overview" && "◈"}
              {item === "Incidents" && "◉"}
              {item === "Risk Intelligence" && "⌁"}
              {item === "Recovery Plans" && "↗"}
              <span>{item}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="system-status">
            <span className="status-dot"></span>
            <div>
              <strong>API Connected</strong>
              <small>Live data connection</small>
            </div>
          </div>
          <p>RECOVERAI · VERSION 0.6.0</p>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <span className="breadcrumb">Workspace /</span>
            <strong>{activePage}</strong>
          </div>
          <div className="topbar-right">
            <span className="environment">● DEVELOPMENT</span>
            <div className="avatar">RA</div>
          </div>
        </header>

        <section className="dashboard">
          <div className="page-heading">
            <div>
              <p className="eyebrow">ENGINEERING & CONSULTING INITIATIVE</p>
              <h1>{activePage}</h1>
              <p className="subtitle">
                Assess infrastructure risks, improve resilience and design
                tailored disaster recovery strategies.
              </p>
            </div>

            <button
              onClick={() => {
                setShowCreateForm(!showCreateForm);
                setFormMessage("");
              }}
              style={{
                background: "#4778f5",
                color: "white",
                border: "none",
                borderRadius: "8px",
                padding: "12px 18px",
                fontWeight: 700,
                cursor: "pointer",
                whiteSpace: "nowrap",
              }}
            >
              + Create Incident
            </button>
          </div>

          {showCreateForm && (
            <section
              className="panel"
              style={{ marginBottom: "22px", maxWidth: "850px" }}
            >
              <div className="panel-heading">
                <div>
                  <h2>Create New Incident</h2>
                  <p>Register a new infrastructure incident</p>
                </div>
                <span className="count-badge">NEW EVENT</span>
              </div>

              <form onSubmit={createIncident}>
                <label style={labelStyle}>
                  Incident Title
                  <input
                    style={fieldStyle}
                    required
                    value={newIncident.title}
                    placeholder="e.g. Database replication failure"
                    onChange={(e) =>
                      setNewIncident({
                        ...newIncident,
                        title: e.target.value,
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
                    value={newIncident.description}
                    placeholder="Describe what happened and which systems are affected..."
                    onChange={(e) =>
                      setNewIncident({
                        ...newIncident,
                        description: e.target.value,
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
                      onChange={(e) =>
                        setNewIncident({
                          ...newIncident,
                          severity: e.target.value,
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
                    RTO (minutes)
                    <input
                      style={fieldStyle}
                      type="number"
                      min="1"
                      required
                      value={newIncident.rto_minutes}
                      onChange={(e) =>
                        setNewIncident({
                          ...newIncident,
                          rto_minutes: Number(e.target.value),
                        })
                      }
                    />
                  </label>

                  <label style={labelStyle}>
                    RPO (minutes)
                    <input
                      style={fieldStyle}
                      type="number"
                      min="1"
                      required
                      value={newIncident.rpo_minutes}
                      onChange={(e) =>
                        setNewIncident({
                          ...newIncident,
                          rpo_minutes: Number(e.target.value),
                        })
                      }
                    />
                  </label>
                </div>

                <label style={labelStyle}>
                  Affected Services
                  <input
                    style={fieldStyle}
                    required
                    value={newIncident.affected_services}
                    placeholder="postgresql, customer-api, payment-service"
                    onChange={(e) =>
                      setNewIncident({
                        ...newIncident,
                        affected_services: e.target.value,
                      })
                    }
                  />
                  <small style={{ color: "#8493aa" }}>
                    Separate service names with commas.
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
                      background: "#4778f5",
                      color: "white",
                      border: "none",
                      borderRadius: "7px",
                      padding: "12px 20px",
                      cursor: saving ? "wait" : "pointer",
                      fontWeight: 700,
                    }}
                  >
                    {saving ? "Saving..." : "Save Incident"}
                  </button>

                  <button
                    type="button"
                    onClick={() => setShowCreateForm(false)}
                    style={{
                      background: "#26344c",
                      color: "white",
                      border: "none",
                      borderRadius: "7px",
                      padding: "12px 20px",
                      cursor: "pointer",
                    }}
                  >
                    Cancel
                  </button>
                </div>

                {formMessage && (
                  <p style={{ color: "#42d69b", marginTop: "15px" }}>
                    {formMessage}
                  </p>
                )}
              </form>
            </section>
          )}

          {loading && <p>Loading RecoverAI data...</p>}
          {error && <p className="red">API Error: {error}</p>}

          {!loading && !error && (
            <>
              <div className="metric-grid">
                <div className="metric-card">
                  <span className="metric-label">TOTAL INCIDENTS</span>
                  <strong>{totalIncidents}</strong>
                  <span className="metric-note">Database records</span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">CRITICAL INCIDENTS</span>
                  <strong className="red">{criticalIncidents}</strong>
                  <span className="metric-note">Require attention</span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">MAXIMUM RISK SCORE</span>
                  <strong>
                    {maximumRisk}
                    <span className="score-unit">/100</span>
                  </strong>
                  <span className="metric-note red">Calculated by risk engine</span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">RECOVERY ACTIONS</span>
                  <strong>{recommendations.length}</strong>
                  <span className="metric-note">
                    For selected incident
                  </span>
                </div>
              </div>

              <div className="content-grid">
                <section className="panel incident-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Recent Incidents</h2>
                      <p>Click an incident to inspect its details</p>
                    </div>
                    <span className="count-badge">
                      {totalIncidents} EVENTS
                    </span>
                  </div>

                  <div className="table-wrapper">
                    <table>
                      <thead>
                        <tr>
                          <th>INCIDENT</th>
                          <th>SEVERITY</th>
                          <th>STATUS</th>
                          <th>RISK</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.map((item) => (
                          <tr
                            key={item.incident.id}
                            onClick={() =>
                              setSelectedIncidentId(item.incident.id)
                            }
                            onKeyDown={(event) => {
                              if (event.key === "Enter") {
                                setSelectedIncidentId(item.incident.id);
                              }
                            }}
                            tabIndex={0}
                            title="View incident details"
                            style={{
                              cursor: "pointer",
                              background:
                                selectedIncidentId === item.incident.id
                                  ? "#1c2b45"
                                  : "transparent",
                            }}
                          >
                            <td>
                              <strong>{item.incident.title}</strong>
                              <small>{item.incident.tenant_id}</small>
                            </td>
                            <td>
                              <span className="severity">
                                {item.incident.severity.toUpperCase()}
                              </span>
                            </td>
                            <td>
                              <span className="status">
                                {item.incident.status.toUpperCase()}
                              </span>
                            </td>
                            <td className="risk-value">
                              {item.risk.risk_score}/100
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>

                <section className="panel health-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Platform Components</h2>
                      <p>Development environment</p>
                    </div>
                  </div>

                  {["API Service", "PostgreSQL", "Risk Engine"].map(
                    (service) => (
                      <div className="service-row" key={service}>
                        <div className="service-icon">◆</div>
                        <span>{service}</span>
                        <span className="healthy">Connected</span>
                      </div>
                    )
                  )}

                  <div className="health-footer">
                    <span className="status-dot"></span>
                    API data successfully retrieved
                  </div>
                </section>
              </div>

              {selectedIncident && (
                <section
                  className="panel"
                  style={{ marginBottom: "20px" }}
                >
                  <div className="panel-heading">
                    <div>
                      <p className="eyebrow">INCIDENT DETAILS</p>
                      <h2>{selectedIncident.incident.title}</h2>
                      <p>
                        Incident ID: {selectedIncident.incident.id}
                      </p>
                    </div>
                    <span className="severity">
                      {selectedIncident.incident.severity.toUpperCase()}
                    </span>
                  </div>

                  <p style={{ color: "#aab7cb", fontSize: "13px" }}>
                    {selectedIncident.incident.description}
                  </p>

                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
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
                      <strong style={{ fontSize: "20px" }}>
                        {selectedIncident.incident.status.toUpperCase()}
                      </strong>
                      <span className="metric-note">Incident state</span>
                    </div>
                  </div>

                  <h3 style={{ fontSize: "14px", marginTop: "25px" }}>
                    Affected Services
                  </h3>

                  <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                    {selectedIncident.incident.affected_services.map(
                      (service) => (
                        <span
                          key={service}
                          className="count-badge"
                        >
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
                      gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))",
                      gap: "25px",
                      marginTop: "28px",
                    }}
                  >
                    <div>
                      <h3 style={{ fontSize: "14px" }}>
                        Risk Factor Analysis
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
                            {factorLabels[key] ?? key}
                          </span>
                          <strong>{value}/100</strong>
                        </div>
                      ))}
                    </div>

                    <div>
                      <h3 style={{ fontSize: "14px" }}>
                        Weighted Contributions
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
                            {factorLabels[key] ?? key}
                          </span>
                          <strong>{value}</strong>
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
                      Recommendations for the selected incident
                    </p>
                  </div>
                  <span className="recommendation-count">
                    {recommendations.length} RECOMMENDATIONS
                  </span>
                </div>

                {recommendations.map((item, index) => (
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
                          "Recovery action recommended by the engine."}
                      </p>
                    </div>
                    <span className="priority-label">
                      {item.priority.toUpperCase()}
                    </span>
                  </div>
                ))}

                <p className="metric-note">
                  Execution mode:{" "}
                  {selectedIncident?.recovery.execution_mode}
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
