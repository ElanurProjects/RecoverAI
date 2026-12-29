
import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { apiRequest } from "./api";

type Service = {
  id: string;
  tenant_id: string;
  name: string;
  description: string | null;
  environment: string;
  region_id?: string | null;
  region?: Region | null;
  status: string;
  criticality_score: number;
  rto_minutes: number;
  rpo_minutes: number;
};

type Region = {
  id: string;
  name: string;
  code: string;
  status: string;
  recovery_mode: string;
};

type Dependency = {
  id: string;
  tenant_id: string;
  dependency_service_id: string;
  dependent_service_id: string;
  description: string | null;
};

type DependencyMap = {
  services: string[];
  dependencies: {
    dependency: string;
    dependent_service: string;
  }[];
  service_count?: number;
  dependency_count?: number;
};

type ImpactResult = {
  failed_service: string;
  impacted_services: {
    service: string;
    dependency_depth: number;
    impact_level: string;
  }[];
  impacted_count: number;
};

type ServiceForm = {
  name: string;
  description: string;
  environment: string;
  region_id?: string | null;
  region?: Region | null;
  status: string;
  criticality_score: number;
  rto_minutes: number;
  rpo_minutes: number;
};

const emptyServiceForm: ServiceForm = {
  name: "",
  description: "",
  environment: "production",
  status: "operational",
  criticality_score: 80,
  rto_minutes: 60,
  rpo_minutes: 15,
};

const panelStyle = {
  background: "#111c30",
  border: "1px solid #263650",
  borderRadius: "10px",
  padding: "20px",
  marginBottom: "20px",
  minWidth: 0,
};

const inputStyle = {
  width: "100%",
  padding: "11px",
  marginTop: "7px",
  marginBottom: "14px",
  borderRadius: "7px",
  border: "1px solid #34435d",
  background: "#0b1425",
  color: "#edf1fa",
  boxSizing: "border-box" as const,
  fontSize: "12px",
};

const buttonStyle = {
  background: "#4778f5",
  color: "white",
  border: "none",
  borderRadius: "7px",
  padding: "10px 15px",
  fontWeight: 700,
  cursor: "pointer",
};

const secondaryButtonStyle = {
  ...buttonStyle,
  background: "#34435d",
};

const labelStyle = {
  color: "#aab7cb",
  fontSize: "12px",
  display: "block",
};

function ServiceDependencyDashboard() {
  const [services, setServices] = useState<Service[]>([]);
  const [regions, setRegions] = useState<Region[]>([]);
  const [assignmentServiceId, setAssignmentServiceId] = useState("");
  const [assignmentRegionId, setAssignmentRegionId] = useState("");
  const [regionForm, setRegionForm] = useState({
    name: "",
    code: "",
    cloud_provider: "",
    location: "",
    status: "active",
    recovery_mode: "active-passive",
  });
  const [dependencies, setDependencies] = useState<Dependency[]>([]);
  const [dependencyMap, setDependencyMap] = useState<DependencyMap | null>(
    null
  );
  const [impact, setImpact] = useState<ImpactResult | null>(null);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deletingId, setDeletingId] = useState("");
  const [analyzing, setAnalyzing] = useState(false);

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [searchText, setSearchText] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const [serviceForm, setServiceForm] = useState<ServiceForm>({
    ...emptyServiceForm,
  });

  const [editingService, setEditingService] = useState<Service | null>(null);
  const [editForm, setEditForm] = useState<ServiceForm>({
    ...emptyServiceForm,
  });

  const [dependencyForm, setDependencyForm] = useState({
    dependency_service_id: "",
    dependent_service_id: "",
    description: "",
  });

  const [selectedService, setSelectedService] = useState("");

  async function loadInventory(showRefresh = false) {
    try {
      if (showRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }

      setError("");
      setMessage("");
      setImpact(null);

      const [serviceData, dependencyData, mapData, regionData] = await Promise.all([
        apiRequest<Service[]>("/inventory/services"),
        apiRequest<Dependency[]>("/inventory/dependencies"),
        apiRequest<DependencyMap>("/services/dependencies"),
        apiRequest<Region[]>("/regions"),
      ]);

      setServices(serviceData);
      setDependencies(dependencyData);
      setDependencyMap(mapData);
      setRegions(regionData);

      setDependencyForm((previous) => ({
        ...previous,
        dependency_service_id: serviceData.some(
          (item) => item.id === previous.dependency_service_id
        )
          ? previous.dependency_service_id
          : serviceData[0]?.id || "",
        dependent_service_id: serviceData.some(
          (item) => item.id === previous.dependent_service_id
        )
          ? previous.dependent_service_id
          : serviceData[1]?.id || "",
      }));

      setSelectedService((previous) => {
        if (previous && !serviceData.some((item) => item.name === previous)) {
          return "";
        }
        return previous;
      });
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Service inventory could not be loaded."
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    void loadInventory();
  }, []);

  function validateServiceForm(form: ServiceForm): string | null {
    if (form.name.trim().length < 2) {
      return "Service name must contain at least 2 characters.";
    }

    if (form.name.trim().length > 150) {
      return "Service name cannot exceed 150 characters.";
    }

    if (
      !Number.isInteger(form.criticality_score) ||
      form.criticality_score < 0 ||
      form.criticality_score > 100
    ) {
      return "Criticality score must be an integer between 0 and 100.";
    }

    if (!Number.isInteger(form.rto_minutes) || form.rto_minutes < 1) {
      return "RTO must be a positive whole number of minutes.";
    }

    if (!Number.isInteger(form.rpo_minutes) || form.rpo_minutes < 0) {
      return "RPO must be a whole number of minutes greater than or equal to zero.";
    }

    return null;
  }

  async function addService(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || deletingId) return;

    const validationError = validateServiceForm(serviceForm);

    if (validationError) {
      setError(validationError);
      setMessage("");
      return;
    }

    try {
      setSaving(true);
      setError("");
      setMessage("");

      await apiRequest<Service>("/inventory/services", {
        method: "POST",
        body: JSON.stringify({
          ...serviceForm,
          name: serviceForm.name.trim(),
          description: serviceForm.description.trim() || null,
        }),
      });

      setMessage("Service successfully registered.");
      setServiceForm({ ...emptyServiceForm });
      await loadInventory(true);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Service registration failed."
      );
    } finally {
      setSaving(false);
    }
  }

  function startEditing(service: Service) {
    setEditingService(service);
    setEditForm({
      name: service.name,
      description: service.description ?? "",
      environment: service.environment,
      status: service.status,
      criticality_score: service.criticality_score,
      rto_minutes: service.rto_minutes,
      rpo_minutes: service.rpo_minutes,
    });
    setError("");
    setMessage("");
  }

  async function updateService(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingService || saving || deletingId) return;

    const validationError = validateServiceForm(editForm);

    if (validationError) {
      setError(validationError);
      setMessage("");
      return;
    }

    try {
      setSaving(true);
      setError("");
      setMessage("");

      await apiRequest<Service>(
        `/inventory/services/${editingService.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({
            ...editForm,
            name: editForm.name.trim(),
            description: editForm.description.trim() || null,
          }),
        }
      );

      setMessage(`${editForm.name.trim()} successfully updated.`);
      setEditingService(null);
      await loadInventory(true);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Service update failed."
      );
    } finally {
      setSaving(false);
    }
  }

  async function removeService(service: Service) {
    if (saving || deletingId || refreshing) return;

    const confirmed = window.confirm(
      `Delete "${service.name}"? Dependency relationships involving this service will also be removed.`
    );

    if (!confirmed) return;

    try {
      setDeletingId(service.id);
      setError("");
      setMessage("");
      setImpact(null);

      await apiRequest<void>(`/inventory/services/${service.id}`, {
        method: "DELETE",
      });

      if (editingService?.id === service.id) {
        setEditingService(null);
      }

      if (selectedService === service.name) {
        setSelectedService("");
      }

      setMessage(`${service.name} successfully deleted.`);
      await loadInventory(true);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Service deletion failed."
      );
    } finally {
      setDeletingId("");
    }
  }

  async function addDependency(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || deletingId) return;

    if (
      !dependencyForm.dependency_service_id ||
      !dependencyForm.dependent_service_id
    ) {
      setError("Select both services before registering a dependency.");
      setMessage("");
      return;
    }

    if (
      dependencyForm.dependency_service_id ===
      dependencyForm.dependent_service_id
    ) {
      setError("A service cannot depend on itself.");
      setMessage("");
      return;
    }

    try {
      setSaving(true);
      setError("");
      setMessage("");

      await apiRequest<Dependency>("/inventory/dependencies", {
        method: "POST",
        body: JSON.stringify({
          ...dependencyForm,
          description: dependencyForm.description.trim() || null,
        }),
      });

      setMessage("Service dependency successfully registered.");
      setDependencyForm((previous) => ({
        ...previous,
        description: "",
      }));

      await loadInventory(true);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Dependency registration failed."
      );
    } finally {
      setSaving(false);
    }
  }

  async function analyzeImpact(serviceName: string) {
    if (analyzing || refreshing || saving || deletingId) return;

    try {
      setError("");
      setMessage("");
      setImpact(null);
      setSelectedService(serviceName);
      setAnalyzing(true);

      const result = await apiRequest<ImpactResult>(
        `/services/dependencies/${encodeURIComponent(serviceName)}/impact`
      );

      setImpact(result);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Impact analysis failed."
      );
    } finally {
      setAnalyzing(false);
    }
  }

  const serviceName = (id: string) =>
    services.find((service) => service.id === id)?.name ?? "Unknown service";

  const query = searchText.trim().toLowerCase();

  const filteredServices = services.filter((service) => {
    const matchesSearch =
      !query ||
      service.name.toLowerCase().includes(query) ||
      (service.description ?? "").toLowerCase().includes(query);

    const matchesStatus =
      statusFilter === "all" || service.status === statusFilter;

    return matchesSearch && matchesStatus;
  });

  const criticalCount = services.filter(
    (service) => service.criticality_score >= 80
  ).length;

  async function createRegion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || deletingId) return;

    const name = regionForm.name.trim();
    const code = regionForm.code.trim().toUpperCase();

    if (name.length < 2 || code.length < 2) {
      setError("Region name and code must contain at least 2 characters.");
      setMessage("");
      return;
    }

    try {
      setSaving(true);
      setError("");
      setMessage("");

      await apiRequest<Region>("/regions", {
        method: "POST",
        body: JSON.stringify({
          ...regionForm,
          name,
          code,
          cloud_provider: regionForm.cloud_provider.trim() || null,
          location: regionForm.location.trim() || null,
        }),
      });

      setRegionForm({
        name: "",
        code: "",
        cloud_provider: "",
        location: "",
        status: "active",
        recovery_mode: "active-passive",
      });

      setMessage("Recovery region successfully created.");
      await loadInventory(true);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Recovery region creation failed."
      );
    } finally {
      setSaving(false);
    }
  }

  async function assignServiceToRegion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!assignmentServiceId || !assignmentRegionId) {
      setError("Select both a service and a region.");
      return;
    }

    try {
      setSaving(true);
      setError("");
      setMessage("");

      await apiRequest<Service>(
        `/regions/${assignmentRegionId}/services/${assignmentServiceId}`,
        { method: "POST" }
      );

      setMessage("Service assigned to the selected region.");
      await loadInventory(true);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to assign service to region."
      );
    } finally {
      setSaving(false);
    }
  }
  if (loading) {
    return (
      <div className="empty-state" aria-live="polite">
        <strong>Loading service inventory</strong>
        <p>Retrieving registered services and dependency relationships.</p>
      </div>
    );
  }

  if (error && services.length === 0) {
    return (
      <div className="error-message" role="alert">
        <strong>Unable to load service inventory.</strong>
        <p>{error}</p>
        <button
          className="secondary"
          type="button"
          disabled={refreshing}
          onClick={() => void loadInventory()}
        >
          {refreshing ? "Retrying..." : "Retry"}
        </button>
      </div>
    );
  }

  return (
    <div aria-busy={refreshing || saving || analyzing || Boolean(deletingId)}>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Regional Service Assignment</h2>
            <p>Assign registered services to configured recovery regions.</p>
          </div>
          <span className="count-badge">{regions.length} REGIONS</span>
        </div>

        <form onSubmit={createRegion} style={{ marginBottom: "20px" }}>
          <h3 style={{ marginTop: 0 }}>Create Recovery Region</h3>
          <p style={{ color: "#aab7cb", fontSize: "12px" }}>
            Configure a recovery location before assigning services.
          </p>

          <div className="form-grid">
            <label>
              Region name
              <input required minLength={2} maxLength={150}
                value={regionForm.name}
                onChange={(e) => setRegionForm({ ...regionForm, name: e.target.value })}
                placeholder="e.g. Primary Region" />
            </label>

            <label>
              Region code
              <input required minLength={2} maxLength={50}
                value={regionForm.code}
                onChange={(e) => setRegionForm({ ...regionForm, code: e.target.value.toUpperCase() })}
                placeholder="e.g. EU-WEST" />
            </label>

            <label>
              Cloud provider (optional)
              <input maxLength={50}
                value={regionForm.cloud_provider}
                onChange={(e) => setRegionForm({ ...regionForm, cloud_provider: e.target.value })}
                placeholder="e.g. AWS" />
            </label>

            <label>
              Location (optional)
              <input maxLength={150}
                value={regionForm.location}
                onChange={(e) => setRegionForm({ ...regionForm, location: e.target.value })}
                placeholder="e.g. Frankfurt" />
            </label>

            <label>
              Region status
              <select value={regionForm.status}
                onChange={(e) => setRegionForm({ ...regionForm, status: e.target.value })}>
                <option value="active">Active</option>
                <option value="degraded">Degraded</option>
                <option value="unavailable">Unavailable</option>
                <option value="inactive">Inactive</option>
              </select>
            </label>

            <label>
              Recovery mode
              <select value={regionForm.recovery_mode}
                onChange={(e) => setRegionForm({ ...regionForm, recovery_mode: e.target.value })}>
                <option value="active-passive">Active-passive</option>
                <option value="active-active">Active-active</option>
                <option value="pilot-light">Pilot light</option>
                <option value="backup-restore">Backup-restore</option>
              </select>
            </label>
          </div>

          <button type="submit" disabled={saving}>
            {saving ? "Creating..." : "Create recovery region"}
          </button>
        </form>

        <form onSubmit={assignServiceToRegion}>
          <div className="form-grid">
            <label>
              Service
              <select
                value={assignmentServiceId}
                onChange={(event) => setAssignmentServiceId(event.target.value)}
                required
              >
                <option value="">Select a service</option>
                {services.map((service) => (
                  <option key={service.id} value={service.id}>
                    {service.name}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Recovery region
              <select
                value={assignmentRegionId}
                onChange={(event) => setAssignmentRegionId(event.target.value)}
                required
              >
                <option value="">Select a region</option>
                {regions.map((region) => (
                  <option key={region.id} value={region.id}>
                    {region.name} ({region.code})
                  </option>
                ))}
              </select>
            </label>
          </div>

          <button type="submit" disabled={saving || regions.length === 0 || services.length === 0}>
            {saving ? "Assigning..." : "Assign service to region"}
          </button>
        </form>

        <div className="table-wrapper">
          <table>
            <thead>
              <tr>
                <th>SERVICE</th>
                <th>REGION</th>
                <th>REGION STATUS</th>
                <th>RECOVERY MODE</th>
              </tr>
            </thead>
            <tbody>
              {services.map((service) => {
                const region = regions.find(
                  (item) => item.id === service.region_id
                );

                return (
                  <tr key={service.id}>
                    <td>{service.name}</td>
                    <td>{region?.name ?? "Unassigned"}</td>
                    <td>{region?.status ?? "—"}</td>
                    <td>{region?.recovery_mode ?? "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      <div className="metric-grid">
        <div className="metric-card">
          <span className="metric-label">REGISTERED SERVICES</span>
          <strong>{dependencyMap?.service_count ?? services.length}</strong>
          <span className="metric-note">Current tenant inventory</span>
        </div>

        <div className="metric-card">
          <span className="metric-label">DEPENDENCY LINKS</span>
          <strong>
            {dependencyMap?.dependency_count ?? dependencies.length}
          </strong>
          <span className="metric-note">Recorded relationships</span>
        </div>

        <div className="metric-card">
          <span className="metric-label">HIGH-CRITICALITY SERVICES</span>
          <strong className="red">{criticalCount}</strong>
          <span className="metric-note">Criticality score 80+</span>
        </div>
      </div>

      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}

      {message && (
        <div className="success-message" role="status">
          {message}
        </div>
      )}

      <section style={panelStyle}>
        <div className="panel-heading">
          <div>
            <h2>Service Inventory</h2>
            <p>
              Services registered for this tenant. Values are configuration
              records, not live infrastructure telemetry.
            </p>
          </div>
          <button
            type="button"
            style={secondaryButtonStyle}
            disabled={refreshing || saving || Boolean(deletingId)}
            onClick={() => void loadInventory(true)}
          >
            {refreshing ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        {refreshing && (
          <div className="info-message" role="status">
            Refreshing tenant inventory. Previous impact results have been
            cleared until the updated dependency data is available.
          </div>
        )}

        <div
          style={{
            display: "flex",
            gap: "10px",
            flexWrap: "wrap",
            marginBottom: "18px",
          }}
        >
          <input
            style={{ ...inputStyle, flex: "1 1 220px", margin: 0 }}
            aria-label="Search services"
            placeholder="Search service name or description..."
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
          />

          <select
            style={{ ...inputStyle, flex: "0 1 190px", margin: 0 }}
            aria-label="Filter services by configured status"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="all">All configured statuses</option>
            <option value="operational">Operational</option>
            <option value="degraded">Degraded</option>
            <option value="maintenance">Maintenance</option>
            <option value="outage">Outage</option>
          </select>
        </div>

        {filteredServices.length === 0 ? (
          <div className="empty-state">
            <strong>
              {services.length === 0
                ? "No services registered yet"
                : "No matching services"}
            </strong>
            <p>
              {services.length === 0
                ? "Register a service below to start building the tenant inventory."
                : "Try a different search term or clear the status filter."}
            </p>
            {services.length > 0 && (
              <button
                type="button"
                className="secondary"
                onClick={() => {
                  setSearchText("");
                  setStatusFilter("all");
                }}
              >
                Clear filters
              </button>
            )}
          </div>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>SERVICE</th>
                  <th>ENVIRONMENT</th>
                  <th>CONFIGURED STATUS</th>
                  <th>CRITICALITY</th>
                  <th>RTO / RPO</th>
                  <th>IMPACT</th>
                  <th>ACTIONS</th>
                </tr>
              </thead>
              <tbody>
                {filteredServices.map((service) => (
                  <tr key={service.id}>
                    <td>
                      <strong>{service.name}</strong>
                      <small>{service.description || "No description"}</small>
                    </td>
                    <td>{service.environment}</td>
                    <td>
                      <span
                        className={`status-badge ${service.status}`}
                        title="Configured inventory value, not live telemetry"
                      >
                        {service.status}
                      </span>
                    </td>
                    <td>
                      <strong>{service.criticality_score}/100</strong>
                    </td>
                    <td>
                      {service.rto_minutes} / {service.rpo_minutes} min
                    </td>
                    <td>
                      <button
                        type="button"
                        className="secondary"
                        disabled={
                          analyzing ||
                          refreshing ||
                          saving ||
                          Boolean(deletingId)
                        }
                        onClick={() => void analyzeImpact(service.name)}
                      >
                        {analyzing && selectedService === service.name
                          ? "Analyzing..."
                          : "Analyze"}
                      </button>
                    </td>
                    <td>
                      <div
                        style={{
                          display: "flex",
                          flexWrap: "wrap",
                          gap: "7px",
                        }}
                      >
                        <button
                          type="button"
                          className="secondary"
                          disabled={saving || refreshing || Boolean(deletingId)}
                          onClick={() => startEditing(service)}
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          className="danger"
                          disabled={
                            saving ||
                            refreshing ||
                            Boolean(deletingId) ||
                            deletingId === service.id
                          }
                          onClick={() => void removeService(service)}
                        >
                          {deletingId === service.id ? "Deleting..." : "Delete"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {editingService && (
        <section style={panelStyle}>
          <div className="panel-heading">
            <div>
              <h2>Edit Service</h2>
              <p>Updating: {editingService.name}</p>
            </div>
            <button
              type="button"
              style={secondaryButtonStyle}
              disabled={saving}
              onClick={() => setEditingService(null)}
            >
              Cancel
            </button>
          </div>

          <form onSubmit={updateService}>
            <label style={labelStyle}>
              Service name
              <input
                style={inputStyle}
                required
                minLength={2}
                maxLength={150}
                value={editForm.name}
                onChange={(event) =>
                  setEditForm({ ...editForm, name: event.target.value })
                }
              />
            </label>

            <label style={labelStyle}>
              Description
              <input
                style={inputStyle}
                maxLength={1000}
                value={editForm.description}
                onChange={(event) =>
                  setEditForm({
                    ...editForm,
                    description: event.target.value,
                  })
                }
              />
            </label>

            <label style={labelStyle}>
              Environment
              <select
                style={inputStyle}
                value={editForm.environment}
                onChange={(event) =>
                  setEditForm({
                    ...editForm,
                    environment: event.target.value,
                  })
                }
              >
                <option value="production">Production</option>
                <option value="staging">Staging</option>
                <option value="development">Development</option>
                <option value="testing">Testing</option>
              </select>
            </label>

            <label style={labelStyle}>
              Configured status
              <select
                style={inputStyle}
                value={editForm.status}
                onChange={(event) =>
                  setEditForm({ ...editForm, status: event.target.value })
                }
              >
                <option value="operational">Operational</option>
                <option value="degraded">Degraded</option>
                <option value="maintenance">Maintenance</option>
                <option value="outage">Outage</option>
              </select>
            </label>

            <label style={labelStyle}>
              Criticality score (0â€“100)
              <input
                style={inputStyle}
                type="number"
                min="0"
                max="100"
                step="1"
                required
                value={editForm.criticality_score}
                onChange={(event) =>
                  setEditForm({
                    ...editForm,
                    criticality_score: Number(event.target.value),
                  })
                }
              />
            </label>

            <label style={labelStyle}>
              RTO target (minutes)
              <input
                style={inputStyle}
                type="number"
                min="1"
                step="1"
                required
                value={editForm.rto_minutes}
                onChange={(event) =>
                  setEditForm({
                    ...editForm,
                    rto_minutes: Number(event.target.value),
                  })
                }
              />
            </label>

            <label style={labelStyle}>
              RPO target (minutes)
              <input
                style={inputStyle}
                type="number"
                min="0"
                step="1"
                required
                value={editForm.rpo_minutes}
                onChange={(event) =>
                  setEditForm({
                    ...editForm,
                    rpo_minutes: Number(event.target.value),
                  })
                }
              />
            </label>

            <button
              style={buttonStyle}
              type="submit"
              disabled={saving || Boolean(deletingId)}
            >
              {saving ? "Updating..." : "Save Changes"}
            </button>
          </form>
        </section>
      )}

      <section style={panelStyle}>
        <div className="panel-heading">
          <div>
            <h2>Service Dependency Graph</h2>
            <p>
              Direction: required service â†’ dependent service. Relationships
              are based on the tenant's registered dependency records.
            </p>
          </div>
        </div>

        {!dependencyMap || dependencyMap.dependencies.length === 0 ? (
          <div className="empty-state">
            <strong>No dependency relationships registered</strong>
            <p>
              Add a dependency below to describe which services rely on others.
            </p>
          </div>
        ) : (
          <div style={{ display: "grid", gap: "12px" }}>
            {dependencyMap.dependencies.map((item, index) => (
              <div
                key={`${item.dependency}-${item.dependent_service}-${index}`}
                style={{
                  display: "flex",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "10px",
                }}
              >
                <div
                  style={{
                    flex: "1 1 180px",
                    minWidth: 0,
                    background: "#172a48",
                    border: "1px solid #31517e",
                    borderRadius: "8px",
                    padding: "15px",
                    textAlign: "center",
                    overflowWrap: "anywhere",
                  }}
                >
                  <small style={{ color: "#8faee8" }}>REQUIRED SERVICE</small>
                  <strong style={{ display: "block", marginTop: "6px" }}>
                    {item.dependency}
                  </strong>
                </div>

                <span
                  aria-label="depends on"
                  style={{
                    color: "#7da4ff",
                    textAlign: "center",
                    fontSize: "24px",
                  }}
                >
                  â†’
                </span>

                <div
                  style={{
                    flex: "1 1 180px",
                    minWidth: 0,
                    background: "#18352f",
                    border: "1px solid #28634e",
                    borderRadius: "8px",
                    padding: "15px",
                    textAlign: "center",
                    overflowWrap: "anywhere",
                  }}
                >
                  <small style={{ color: "#75d6ad" }}>DEPENDENT SERVICE</small>
                  <strong style={{ display: "block", marginTop: "6px" }}>
                    {item.dependent_service}
                  </strong>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 260px), 1fr))",
          gap: "20px",
        }}
      >
        <section style={panelStyle}>
          <h2>Add Service</h2>
          <p style={{ color: "#aab7cb", fontSize: "12px", lineHeight: 1.6 }}>
            Register a service and its recovery objectives in the current
            tenant inventory.
          </p>

          <form onSubmit={addService}>
            <label style={labelStyle}>
              Service name
              <input
                style={inputStyle}
                required
                minLength={2}
                maxLength={150}
                value={serviceForm.name}
                onChange={(event) =>
                  setServiceForm({
                    ...serviceForm,
                    name: event.target.value,
                  })
                }
                placeholder="e.g. customer-api"
              />
            </label>

            <label style={labelStyle}>
              Description
              <input
                style={inputStyle}
                maxLength={1000}
                value={serviceForm.description}
                onChange={(event) =>
                  setServiceForm({
                    ...serviceForm,
                    description: event.target.value,
                  })
                }
                placeholder="Service purpose"
              />
            </label>

            <label style={labelStyle}>
              Environment
              <select
                style={inputStyle}
                value={serviceForm.environment}
                onChange={(event) =>
                  setServiceForm({
                    ...serviceForm,
                    environment: event.target.value,
                  })
                }
              >
                <option value="production">Production</option>
                <option value="staging">Staging</option>
                <option value="development">Development</option>
                <option value="testing">Testing</option>
              </select>
            </label>

            <label style={labelStyle}>
              Criticality score (0â€“100)
              <input
                style={inputStyle}
                type="number"
                min="0"
                max="100"
                step="1"
                required
                value={serviceForm.criticality_score}
                onChange={(event) =>
                  setServiceForm({
                    ...serviceForm,
                    criticality_score: Number(event.target.value),
                  })
                }
              />
            </label>

            <label style={labelStyle}>
              RTO target (minutes)
              <input
                style={inputStyle}
                type="number"
                min="1"
                step="1"
                required
                value={serviceForm.rto_minutes}
                onChange={(event) =>
                  setServiceForm({
                    ...serviceForm,
                    rto_minutes: Number(event.target.value),
                  })
                }
              />
            </label>

            <label style={labelStyle}>
              RPO target (minutes)
              <input
                style={inputStyle}
                type="number"
                min="0"
                step="1"
                required
                value={serviceForm.rpo_minutes}
                onChange={(event) =>
                  setServiceForm({
                    ...serviceForm,
                    rpo_minutes: Number(event.target.value),
                  })
                }
              />
            </label>

            <button
              style={buttonStyle}
              type="submit"
              disabled={saving || Boolean(deletingId)}
            >
              {saving ? "Saving..." : "Register Service"}
            </button>
          </form>
        </section>

        <section style={panelStyle}>
          <h2>Add Dependency</h2>
          <p style={{ color: "#aab7cb", fontSize: "12px", lineHeight: 1.6 }}>
            Define which registered service another service depends on.
          </p>

          <form onSubmit={addDependency}>
            <label style={labelStyle}>
              Required service
              <select
                style={inputStyle}
                required
                value={dependencyForm.dependency_service_id}
                onChange={(event) =>
                  setDependencyForm({
                    ...dependencyForm,
                    dependency_service_id: event.target.value,
                  })
                }
              >
                <option value="">Select service</option>
                {services.map((service) => (
                  <option key={service.id} value={service.id}>
                    {service.name}
                  </option>
                ))}
              </select>
            </label>

            <label style={labelStyle}>
              Dependent service
              <select
                style={inputStyle}
                required
                value={dependencyForm.dependent_service_id}
                onChange={(event) =>
                  setDependencyForm({
                    ...dependencyForm,
                    dependent_service_id: event.target.value,
                  })
                }
              >
                <option value="">Select service</option>
                {services.map((service) => (
                  <option key={service.id} value={service.id}>
                    {service.name}
                  </option>
                ))}
              </select>
            </label>

            <label style={labelStyle}>
              Description
              <input
                style={inputStyle}
                maxLength={500}
                value={dependencyForm.description}
                onChange={(event) =>
                  setDependencyForm({
                    ...dependencyForm,
                    description: event.target.value,
                  })
                }
                placeholder="Optional relationship details"
              />
            </label>

            <button
              style={buttonStyle}
              type="submit"
              disabled={
                saving ||
                Boolean(deletingId) ||
                services.length < 2 ||
                !dependencyForm.dependency_service_id ||
                !dependencyForm.dependent_service_id ||
                dependencyForm.dependency_service_id ===
                  dependencyForm.dependent_service_id
              }
            >
              {saving ? "Saving..." : "Register Dependency"}
            </button>
          </form>

          <div style={{ marginTop: "22px" }}>
            <h3 style={{ fontSize: "14px" }}>Registered Relationships</h3>
            {dependencies.length === 0 ? (
              <p style={{ color: "#aab7cb", fontSize: "12px" }}>
                No relationships recorded yet.
              </p>
            ) : (
              dependencies.map((dependency) => (
                <p
                  key={dependency.id}
                  style={{
                    color: "#aab7cb",
                    fontSize: "12px",
                    borderBottom: "1px solid #263650",
                    paddingBottom: "9px",
                    lineHeight: 1.6,
                  }}
                >
                  <strong>
                    {serviceName(dependency.dependency_service_id)}
                  </strong>
                  {" â†’ "}
                  <strong>
                    {serviceName(dependency.dependent_service_id)}
                  </strong>
                  {dependency.description && (
                    <small style={{ display: "block", marginTop: "4px" }}>
                      {dependency.description}
                    </small>
                  )}
                </p>
              ))
            )}
          </div>
        </section>
      </div>

      {analyzing && (
        <section className="panel" aria-live="polite">
          <strong>Analyzing service impact...</strong>
          <p className="metric-note">
            Evaluating downstream services using the registered dependency
            relationships.
          </p>
        </section>
      )}

      {impact && (
        <section style={panelStyle}>
          <div className="panel-heading">
            <div>
              <h2>Service Impact Analysis</h2>
              <p>
                Scenario: the service <strong>{selectedService}</strong> becomes
                unavailable.
              </p>
            </div>
            <span className="count-badge">
              {impact.impacted_count} AFFECTED
            </span>
          </div>

          <div className="info-message">
            This is a dependency-based scenario analysis using registered
            inventory relationships. It does not confirm actual production
            outages or execute failover.
          </div>

          {impact.impacted_count === 0 ? (
            <div className="empty-state">
              <strong>No dependent services identified</strong>
              <p>
                No downstream services were found in the registered dependency
                map for this scenario.
              </p>
            </div>
          ) : (
            impact.impacted_services.map((item) => (
              <div
                className="recovery-item"
                key={`${item.service}-${item.dependency_depth}`}
              >
                <span className="priority">{item.dependency_depth}</span>
                <div>
                  <strong>{item.service}</strong>
                  <p>
                    {item.impact_level.toUpperCase()} IMPACT Â· Dependency depth{" "}
                    {item.dependency_depth}
                  </p>
                </div>
              </div>
            ))
          )}
        </section>
      )}
    </div>
  );
}

export default ServiceDependencyDashboard;
