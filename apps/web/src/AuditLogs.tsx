
import { useCallback, useEffect, useState } from "react";
import { apiRequest, downloadProtectedFile } from "./api";

type AuditLog = {
  id: string;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown> | null;
  regional_priority_method?: string | null;
  regional_priority_summary?: {
    assessment_count?: number;
    average_region_priority_score?: number | null;
    highest_region_priority_score?: number | null;
    highest_priority_region?: {
      name?: string | null;
      code?: string | null;
    } | null;
    available?: boolean;
    basis?: string | null;
  } | null;  created_at: string;
};

type AuditResponse = {
  count: number;
  total: number;
  limit: number;
  offset: number;
  logs: AuditLog[];
};

type RecoveryReport = {
  audit_id: string;
  incident_id: string | null;
  report_id: string | null;
  failed_service: string | null;
  risk_score: number | null;
  risk_level: string | null;
  recovery_steps: number | null;
  service_risk_assessment_count: number | null;
  highest_service_risk_score: number | null;
  highest_service_risk_level: string | null;
  highest_risk_service: string | null;
  risk_method: string | null;
  priority_method: string | null;
  recovery_ordering_method: string | null;
  recovery_ordering_status: string | null;
  cycle_detected: boolean | null;
  blocked_services: string[] | null;
  plan_status: string | null;
  execution_mode: string | null;
  format: string | null;
  regional_priority_method?: string | null;
  regional_priority_summary?: {
    assessment_count?: number;
    average_region_priority_score?: number | null;
    highest_region_priority_score?: number | null;
    highest_priority_region?: {
      name?: string | null;
      code?: string | null;
    } | null;
    available?: boolean;
    basis?: string | null;
  } | null;  created_at: string;
};

type ReportHistoryResponse = {
  total: number;
  limit: number;
  offset: number;
  reports: RecoveryReport[];
};

const controlStyle: React.CSSProperties = {
  background: "#101827",
  color: "#e5e7eb",
  border: "1px solid #475569",
  borderRadius: 7,
  padding: "10px 12px",
  minWidth: 0,
  width: "100%",
  boxSizing: "border-box",
};

const buttonStyle: React.CSSProperties = {
  background: "#263b5c",
  color: "#ffffff",
  border: "1px solid #3c5273",
  borderRadius: 7,
  padding: "9px 14px",
  cursor: "pointer",
  fontWeight: 600,
};

const headerCellStyle: React.CSSProperties = {
  color: "#94a3b8",
  fontSize: 11,
  textAlign: "left",
  padding: "12px 10px",
  borderBottom: "1px solid #34435d",
  whiteSpace: "nowrap",
};

const cellStyle: React.CSSProperties = {
  color: "#cbd5e1",
  fontSize: 12,
  padding: "13px 10px",
  borderBottom: "1px solid #253149",
  verticalAlign: "top",
};

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Invalid date";
  }

  return date.toLocaleString("en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function dateToIso(value: string, endOfDay = false): string {
  if (!value) return "";

  const date = new Date(
    `${value}T${endOfDay ? "23:59:59.999" : "00:00:00"}`
  );

  if (Number.isNaN(date.getTime())) return "";

  return date.toISOString();
}

function formatAuditAction(action: string): string {
  const labels: Record<string, string> = {
    "incident.created": "Incident Created",
    "incident.status_changed": "Incident Status Changed",
    recovery_report_generated: "Recovery Report Generated",
    recovery_report_recreated: "Recovery Report Recreated",
    resilience_report_generated: "Resilience Report Generated",
  };

  return labels[action] ?? action.replaceAll("_", " ");
}

function formatIncidentStatus(value: unknown): string {
  if (typeof value !== "string") return "-";

  const labels: Record<string, string> = {
    detected: "Detected",
    investigating: "Investigating",
    recovery_in_progress: "Recovery in Progress",
    resolved: "Resolved",
  };

  return labels[value] ?? value.replaceAll("_", " ");
}

function formatResourceType(value: string): string {
  return value.replaceAll("_", " ").replaceAll(".", " ");
}

function formatStatus(value: string | null | undefined): string {
  if (!value) return "-";
  return value.replaceAll("_", " ");
}

function formatRiskLevel(value: string | null | undefined): string {
  if (!value) return "-";
  return value.toUpperCase();
}

function downloadBlob(blob: Blob, filename: string): void {
  const objectUrl = window.URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = objectUrl;
  link.download = filename;

  document.body.appendChild(link);
  link.click();
  link.remove();

  window.setTimeout(() => {
    window.URL.revokeObjectURL(objectUrl);
  }, 1000);
}

export default function AuditLogs() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [reports, setReports] = useState<RecoveryReport[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [downloadError, setDownloadError] = useState("");
  const [downloadingId, setDownloadingId] = useState("");

  const [limit, setLimit] = useState(50);
  const [offset, setOffset] = useState(0);

  const [action, setAction] = useState("");
  const [resourceType, setResourceType] = useState("");
  const [search, setSearch] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const [auditTotal, setAuditTotal] = useState(0);
  const [reportTotal, setReportTotal] = useState(0);

  const [refreshKey, setRefreshKey] = useState(0);

  const loadData = useCallback(async () => {
    if (startDate && endDate && startDate > endDate) {
      setError("Start date cannot be later than end date.");
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      setError("");

      const params = new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
      });

      if (action.trim()) {
        params.set("action", action.trim());
      }

      if (resourceType.trim()) {
        params.set("resource_type", resourceType.trim());
      }

      if (search.trim().length >= 2) {
        params.set("search", search.trim());
      }

      if (startDate) {
        params.set("start_date", dateToIso(startDate));
      }

      if (endDate) {
        params.set("end_date", dateToIso(endDate, true));
      }

      const [auditResponse, reportResponse] = await Promise.all([
        apiRequest<AuditResponse>(
          `/audit/logs?${params.toString()}`
        ),
        apiRequest<ReportHistoryResponse>(
          "/reports/recovery/history?limit=200&offset=0"
        ),
      ]);

      setLogs(auditResponse.logs ?? []);
      setAuditTotal(auditResponse.total ?? 0);
      setReports(reportResponse.reports ?? []);
      setReportTotal(reportResponse.total ?? 0);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Audit and report history could not be loaded."
      );
    } finally {
      setLoading(false);
    }
  }, [
    limit,
    offset,
    action,
    resourceType,
    search,
    startDate,
    endDate,
    refreshKey,
  ]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadData();
    }, 250);

    return () => window.clearTimeout(timer);
  }, [loadData]);

  async function recreateReport(report: RecoveryReport) {
    try {
      setDownloadingId(report.audit_id);
      setDownloadError("");

      const blob = await downloadProtectedFile(
        `/reports/recovery/history/${encodeURIComponent(
          report.audit_id
        )}/pdf`
      );

      const filename = `RecoverAI-${
        report.report_id ?? "recreated"
      }-recreated.pdf`;

      downloadBlob(blob, filename);

      setRefreshKey((current) => current + 1);
    } catch (err) {
      setDownloadError(
        err instanceof Error
          ? err.message
          : "The recovery report could not be recreated."
      );
    } finally {
      setDownloadingId("");
    }
  }

  function resetFilters() {
    setAction("");
    setResourceType("");
    setSearch("");
    setStartDate("");
    setEndDate("");
    setOffset(0);
    setDownloadError("");
  }

  const invalidDateRange = Boolean(
    startDate && endDate && startDate > endDate
  );

  return (
    <section
      style={{
        display: "grid",
        gap: 20,
        color: "#e5e7eb",
        minWidth: 0,
      }}
    >
      <div className="page-heading">
        <div>
          <span className="eyebrow">SECURITY & GOVERNANCE</span>
          <h1>Audit & Security Center</h1>
          <p className="subtitle">
            Tenant-scoped activity records, operational history, and
            recovery report management.
          </p>
        </div>

        <span className="status-badge">AUDIT HISTORY</span>
      </div>

      <div
        className="metric-grid"
        style={{
          gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
        }}
      >
        <div className="metric-card">
          <span className="metric-label">TOTAL AUDIT EVENTS</span>
          <strong>{auditTotal}</strong>
          <span className="metric-note">Matching current filters</span>
        </div>

        <div className="metric-card">
          <span className="metric-label">RECOVERY REPORTS</span>
          <strong>{reportTotal}</strong>
          <span className="metric-note">Recorded report history</span>
        </div>

        <div className="metric-card">
          <span className="metric-label">DISPLAYED EVENTS</span>
          <strong>{logs.length}</strong>
          <span className="metric-note">Current page</span>
        </div>
      </div>

      <div className="panel">
        <div className="panel-heading">
          <div>
            <h2>Audit Filters</h2>
            <p>
              Narrow activity records by action, resource, search term,
              or date range.
            </p>
          </div>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
            gap: 12,
          }}
        >
          <label className="form-field">
            <span>Search</span>
            <input
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setOffset(0);
              }}
              placeholder="Search action or resource..."
              style={controlStyle}
            />
          </label>

          <label className="form-field">
            <span>Action type</span>
            <input
              value={action}
              onChange={(event) => {
                setAction(event.target.value);
                setOffset(0);
              }}
              placeholder="e.g. incident.created"
              style={controlStyle}
            />
          </label>

          <label className="form-field">
            <span>Resource type</span>
            <input
              value={resourceType}
              onChange={(event) => {
                setResourceType(event.target.value);
                setOffset(0);
              }}
              placeholder="e.g. incident"
              style={controlStyle}
            />
          </label>

          <label className="form-field">
            <span>Start date</span>
            <input
              type="date"
              value={startDate}
              max={endDate || undefined}
              onChange={(event) => {
                setStartDate(event.target.value);
                setOffset(0);
              }}
              style={controlStyle}
            />
          </label>

          <label className="form-field">
            <span>End date</span>
            <input
              type="date"
              value={endDate}
              min={startDate || undefined}
              onChange={(event) => {
                setEndDate(event.target.value);
                setOffset(0);
              }}
              style={controlStyle}
            />
          </label>

          <label className="form-field">
            <span>Records per page</span>
            <select
              value={limit}
              onChange={(event) => {
                setLimit(Number(event.target.value));
                setOffset(0);
              }}
              style={controlStyle}
            >
              <option value={25}>25 records</option>
              <option value={50}>50 records</option>
              <option value={100}>100 records</option>
              <option value={200}>200 records</option>
            </select>
          </label>
        </div>

        {invalidDateRange && (
          <div className="error-message" role="alert">
            Start date cannot be later than end date.
          </div>
        )}

        <div className="card-actions" style={{ marginTop: 16 }}>
          <button
            type="button"
            className="primary"
            onClick={() => setRefreshKey((current) => current + 1)}
            disabled={loading || invalidDateRange}
          >
            {loading ? "Loading..." : "Refresh Records"}
          </button>

          <button
            type="button"
            className="secondary"
            onClick={resetFilters}
            disabled={loading}
          >
            Clear Filters
          </button>
        </div>

        {search.trim().length === 1 && (
          <p className="metric-note">
            Enter at least two characters to apply text search.
          </p>
        )}
      </div>

      {error && (
        <div className="error-message" role="alert">
          <strong>Unable to load audit data</strong>
          <p>{error}</p>
        </div>
      )}

      {downloadError && (
        <div className="error-message" role="alert">
          <strong>Report download failed</strong>
          <p>{downloadError}</p>
        </div>
      )}

      {loading && (
        <div className="info-message" role="status">
          Loading tenant audit records and recovery report history...
        </div>
      )}

      {!loading && !error && (
        <>
          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>Audit Event History</h2>
                <p>
                  Recorded actions associated with this tenant.
                </p>
              </div>

              <span className="count-badge">
                {auditTotal} EVENTS
              </span>
            </div>

            {logs.length === 0 ? (
              <div className="empty-state">
                <strong>No audit events found</strong>
                <p>
                  No records match the selected filters. Try changing
                  your search criteria or clearing the filters.
                </p>
              </div>
            ) : (
              <div style={{ overflowX: "auto" }}>
                <table
                  style={{
                    width: "100%",
                    borderCollapse: "collapse",
                    minWidth: 850,
                  }}
                >
                  <thead>
                    <tr>
                      {[
                        "TIME",
                        "ACTION",
                        "RESOURCE",
                        "RESOURCE ID",
                        "USER ID",
                        "DETAILS",
                      ].map((heading) => (
                        <th key={heading} style={headerCellStyle}>
                          {heading}
                        </th>
                      ))}
                    </tr>
                  </thead>

                  <tbody>
                    {logs.map((log) => (
                      <tr key={log.id}>
                        <td style={cellStyle}>
                          {formatDate(log.created_at)}
                        </td>

                        <td style={cellStyle}>
                          <strong>
                            {formatAuditAction(log.action)}
                          </strong>
                        </td>

                        <td style={cellStyle}>
                          {formatResourceType(log.resource_type)}
                        </td>

                        <td style={cellStyle}>
                          <code>{log.resource_id ?? "-"}</code>
                        </td>

                        <td style={cellStyle}>
                          <code>{log.user_id ?? "-"}</code>
                        </td>

                        <td style={cellStyle}>
                          <details>
                            <summary
                              style={{
                                cursor: "pointer",
                                color: "#93b4f5",
                              }}
                            >
                              View details
                            </summary>

                            <pre
                              style={{
                                whiteSpace: "pre-wrap",
                                overflowWrap: "anywhere",
                                color: "#94a3b8",
                                fontSize: 11,
                                maxWidth: 320,
                                maxHeight: 240,
                                overflowY: "auto",
                              }}
                            >
                              {log.action === "incident.status_changed" ? (
                                <>
                                  <strong style={{ color: "#e5e7eb" }}>
                                    {String(
                                      log.details?.incident_title ??
                                        "Incident"
                                    )}
                                  </strong>
                                  {"\n"}
                                  Previous status:{" "}
                                  {formatIncidentStatus(
                                    log.details?.previous_status
                                  )}
                                  {"\n"}
                                  New status:{" "}
                                  {formatIncidentStatus(
                                    log.details?.new_status
                                  )}
                                </>
                              ) : (
                                JSON.stringify(log.details ?? {}, null, 2)
                              )}
                            </pre>
                          </details>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                flexWrap: "wrap",
                gap: 12,
                marginTop: 18,
              }}
            >
              <span className="metric-note">
                Showing {logs.length} of {auditTotal} matching events
              </span>

              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  disabled={offset === 0 || loading}
                  onClick={() =>
                    setOffset(Math.max(0, offset - limit))
                  }
                  style={{
                    ...buttonStyle,
                    opacity: offset === 0 ? 0.5 : 1,
                  }}
                >
                  Previous
                </button>

                <button
                  type="button"
                  disabled={offset + limit >= auditTotal || loading}
                  onClick={() => setOffset(offset + limit)}
                  style={{
                    ...buttonStyle,
                    opacity:
                      offset + limit >= auditTotal ? 0.5 : 1,
                  }}
                >
                  Next
                </button>
              </div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-heading">
              <div>
                <h2>Recovery Report History</h2>
                <p>
                  Previously generated recovery reports associated with
                  incidents in this tenant.
                </p>
              </div>

              <span className="count-badge">
                {reportTotal} REPORTS
              </span>
            </div>

            <div className="info-message">
              Historical PDFs are recreated using the current incident
              data and report-generation logic. They are not guaranteed
              to be byte-for-byte copies of the original documents.
            </div>

            {reports.length === 0 ? (
              <div className="empty-state">
                <strong>No recovery reports yet</strong>
                <p>
                  Generated recovery reports will appear here.
                </p>
              </div>
            ) : (
              <div style={{ overflowX: "auto" }}>
                <table
                  style={{
                    width: "100%",
                    borderCollapse: "collapse",
                    minWidth: 1250,
                  }}
                >
                  <thead>
                    <tr>
                      {[
                        "GENERATED",
                        "REPORT ID",
                        "FAILED SERVICE",
                        "INCIDENT RISK",
                        "HIGHEST SERVICE RISK",
                        "SERVICES ASSESSED",
                        "ORDER VALIDATION",
                        "REGION ASSESSMENTS",
                        "AVG REGION PRIORITY",
                        "HIGHEST REGION PRIORITY",
                        "RECOVERY STEPS",
                        "ACTION",
                      ].map((heading) => (
                        <th key={heading} style={headerCellStyle}>
                          {heading}
                        </th>
                      ))}
                    </tr>
                  </thead>

                  <tbody>
                    {reports.map((report) => (
                      <tr key={report.audit_id}>
                        <td style={cellStyle}>
                          {formatDate(report.created_at)}
                        </td>

                        <td style={cellStyle}>
                          <code>{report.report_id ?? "-"}</code>
                          <div style={{ marginTop: 5, color: "#94a3b8" }}>
                            {report.incident_id
                              ? `${report.incident_id.slice(0, 8)}...`
                              : "No incident ID"}
                          </div>
                        </td>

                        <td style={cellStyle}>
                          {report.failed_service ?? "-"}
                        </td>

                        <td style={cellStyle}>
                          <strong>
                            {report.risk_score ?? "-"}
                          </strong>
                          <div style={{ color: "#94a3b8", marginTop: 4 }}>
                            {formatRiskLevel(report.risk_level)}
                          </div>
                        </td>

                        <td style={cellStyle}>
                          <strong>
                            {report.highest_service_risk_score ?? "-"}
                          </strong>
                          <div style={{ marginTop: 4 }}>
                            {report.highest_risk_service ?? "Not available"}
                          </div>
                          <div style={{ color: "#94a3b8", marginTop: 3 }}>
                            {formatRiskLevel(
                              report.highest_service_risk_level
                            )}
                          </div>
                        </td>

                        <td style={cellStyle}>
                          {report.service_risk_assessment_count ?? "-"}
                        </td>

                        <td style={cellStyle}>
                          {report.cycle_detected ? (
                            <strong style={{ color: "#fca5a5" }}>
                              Cycle detected
                            </strong>
                          ) : (
                            <strong style={{ color: "#86efac" }}>
                              {formatStatus(
                                report.recovery_ordering_status
                              )}
                            </strong>
                          )}

                          {report.blocked_services &&
                            report.blocked_services.length > 0 && (
                              <div
                                style={{
                                  color: "#fca5a5",
                                  marginTop: 5,
                                  maxWidth: 190,
                                  overflowWrap: "anywhere",
                                }}
                              >
                                Blocked: {report.blocked_services.join(", ")}
                              </div>
                            )}
                        </td>

                        <td style={cellStyle}>
                          {report.regional_priority_summary?.assessment_count ?? "-"}
                        </td>

                        <td style={cellStyle}>
                          {report.regional_priority_summary?.average_region_priority_score != null
                            ? report.regional_priority_summary.average_region_priority_score.toFixed(1)
                            : "-"}
                        </td>

                        <td style={cellStyle}>
                          {report.regional_priority_summary?.highest_region_priority_score != null
                            ? report.regional_priority_summary.highest_region_priority_score.toFixed(1)
                            : "-"}
                        </td>

                        <td style={cellStyle}>
                          {report.recovery_steps ?? "-"}
                        </td>

                        <td style={cellStyle}>
                          <button
                            type="button"
                            disabled={downloadingId === report.audit_id}
                            onClick={() => void recreateReport(report)}
                            style={{
                              ...buttonStyle,
                              opacity:
                                downloadingId === report.audit_id
                                  ? 0.6
                                  : 1,
                              whiteSpace: "nowrap",
                            }}
                          >
                            {downloadingId === report.audit_id
                              ? "Creating PDF..."
                              : "Recreate PDF"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div
              style={{
                marginTop: 14,
                display: "grid",
                gap: 6,
                color: "#94a3b8",
                fontSize: 11,
              }}
            >
              <span>
                Risk method: {reports.find((item) => item.risk_method)?.risk_method ?? "Not available"}
              </span>
              <span>
                Priority method: {reports.find((item) => item.priority_method)?.priority_method ?? "Not available"}
              </span>
              <span>
                Ordering method: {reports.find((item) => item.recovery_ordering_method)?.recovery_ordering_method ?? "Not available"}
              </span>
            </div>
          </div>
        </>
      )}

      <div className="info-message">
        <strong>Audit scope</strong>
        <p>
          This screen displays audit events and report history recorded
          by RecoverAI for the authenticated tenant. Risk and priority
          values are prototype assessments based on configured data and
          heuristics. They are not measured failure probabilities or
          proof of production infrastructure monitoring.
        </p>
      </div>
    </section>
  );
}
