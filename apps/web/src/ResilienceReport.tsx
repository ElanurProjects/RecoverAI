
import { useCallback, useEffect, useState } from "react";
import { apiRequest, downloadProtectedFile } from "./api";
import "./ResilienceReport.css";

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
  services?: {
    service: string;
    resilience_exposure_score: number;
    exposure_level: string;
  }[];
};

type Finding = {
  type: string;
  severity: string;
  service?: string;
  region?: {
    id?: string;
    name?: string;
    code?: string;
    status?: string;
    recovery_mode?: string;
  } | null;
  exposure_score: number;
  risk_density_score?: number;
  description: string;
};

type Recommendation = {
  service: string;
  region?: {
    id?: string;
    name?: string;
    code?: string;
  } | null;
  priority: string;
  recommendation: string;
};

type ServiceAssessment = {
  service: string;
  region?: {
    id: string;
    name: string;
    code: string;
    status: string;
    recovery_mode: string;
  } | null;
  criticality_score: number;
  direct_dependents: number;
  downstream_impact_count: number;
  resilience_exposure_score: number;
  potential_single_point_of_failure: boolean;
};

type ResilienceReportData = {
  report_title?: string;
  report_id: string;
  tenant_id?: string;
  generated_at?: string;
  assessment_type?: string;
  executive_summary?: {
    service_count: number;
    dependency_count: number;
    region_count?: number;
    assigned_service_count?: number;
    unassigned_service_count?: number;
    potential_single_points_of_failure: number;
    critical_exposure_services: number;
    high_exposure_services: number;
    highest_exposure_score: number;
    critical_regional_service_count?: number;
    high_regional_service_count?: number;
    highest_regional_risk_density?: number;
    highest_risk_region?: {
      id: string;
      name: string;
      code: string;
      risk_density_score: number;
      average_exposure_score: number;
      highest_exposure_score: number;
      risk_level: string;
    } | null;
    summary: string;
  };
  regions?: RegionRisk[];
  region_risk_summary?: {
    region_count: number;
    assigned_service_count: number;
    unassigned_service_count: number;
    critical_exposure_service_count: number;
    high_exposure_service_count: number;
    moderate_exposure_service_count: number;
    highest_risk_region: RegionRisk | null;
    regions: RegionRisk[];
    unassigned_services: {
      service: string;
      resilience_exposure_score: number;
      exposure_level: string;
    }[];
    method: string;
    limitations: string[];
  };
  summary?: string;
  findings?: Finding[];
  service_assessments?: ServiceAssessment[];
  recommendations?: Recommendation[];
  scope_and_limitations?: string[];
  status?: string;
  execution_mode?: string;
  assessment_basis?: string;
};

function formatDate(value?: string): string {
  if (!value) return "Not provided";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString("en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function formatLabel(value?: string): string {
  if (!value) return "Not specified";
  return value.replaceAll("_", " ");
}

function priorityClass(value: string): string {
  return value
    .toLowerCase()
    .replaceAll(" ", "-")
    .replaceAll("_", "-");
}

function getSeverityLabel(value: string): string {
  return value.replaceAll("_", " ").toUpperCase();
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

export default function ResilienceReport() {
  const [report, setReport] = useState<ResilienceReportData | null>(null);

  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);

  const [error, setError] = useState("");
  const [downloadError, setDownloadError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const loadReport = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const result = await apiRequest<ResilienceReportData>(
        "/reports/resilience"
      );

      setReport(result);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load the RecoverAI report."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadReport();
  }, [loadReport, refreshKey]);

  async function downloadPdf() {
    try {
      setDownloading(true);
      setDownloadError("");

      const pdfBlob = await downloadProtectedFile(
        "/reports/resilience/pdf"
      );

      downloadBlob(
        pdfBlob,
        `RecoverAI-Resilience-Assessment-${report?.report_id ?? "sample"}.pdf`
      );
    } catch (err) {
      setDownloadError(
        err instanceof Error
          ? err.message
          : "PDF download failed."
      );
    } finally {
      setDownloading(false);
    }
  }

  const summary = report?.executive_summary;
  const findings = report?.findings ?? [];
  const services = report?.service_assessments ?? [];
  const recommendations = report?.recommendations ?? [];
  const limitations = report?.scope_and_limitations ?? [];
  const regions =
    report?.region_risk_summary?.regions ??
    report?.regions ??
    [];
  const unassignedServices =
    report?.region_risk_summary?.unassigned_services ?? [];
  const highestRiskRegion =
    report?.region_risk_summary?.highest_risk_region ??
    summary?.highest_risk_region ??
    null;

  return (
    <section className="report-panel">
      <div className="report-heading">
        <div>
          <span className="report-eyebrow">
            DEMO / REFERENCE ASSESSMENT
          </span>

          <h2>Resilience Assessment Report</h2>

          <p>
            A sample engineering assessment based on registered service
            inventory, configured dependencies, declared criticality,
            and manually maintained region assignments.
          </p>
        </div>

        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: 8,
          }}
        >
          <button
            type="button"
            className="secondary"
            onClick={() => setRefreshKey((current) => current + 1)}
            disabled={loading}
          >
            Refresh
          </button>

          <button
            type="button"
            className="report-download-button"
            onClick={() => void downloadPdf()}
            disabled={loading || !report || downloading}
          >
            {downloading ? "Generating PDF..." : "Download PDF"}
          </button>
        </div>
      </div>

      {loading && (
        <div className="report-message" role="status">
          Loading resilience report preview...
        </div>
      )}

      {error && (
        <div className="report-error" role="alert">
          <strong>Report unavailable</strong>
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

      {downloadError && (
        <div className="report-error" role="alert">
          <strong>PDF download failed</strong>
          <p>{downloadError}</p>
        </div>
      )}

      {!loading && !error && !report && (
        <div className="report-message">
          <strong>No report data available</strong>
          <p>
            The report endpoint returned no data. Refresh to try again.
          </p>
        </div>
      )}

      {report && (
        <div className="report-content">
          <div className="report-document-header">
            <div>
              <span className="report-eyebrow">
                RECOVERAI · ENGINEERING & CONSULTING
              </span>

              <h3>
                {report.report_title ?? "Resilience Assessment"}
              </h3>

              <p>Report ID: {report.report_id}</p>

              <p>
                Tenant: {report.tenant_id ?? "Authenticated tenant"}
              </p>

              <p>Generated: {formatDate(report.generated_at)}</p>

              {report.assessment_type && (
                <p>
                  Assessment type: {formatLabel(report.assessment_type)}
                </p>
              )}
            </div>

            <span className="report-status">
              {getSeverityLabel(report.status ?? "generated")}
            </span>
          </div>

          <div className="report-summary">
            <h3>Executive Summary</h3>

            <p>
              {summary?.summary ??
                report.summary ??
                "The assessment report was generated from the available tenant service configuration."}
            </p>
          </div>

          <div className="report-metrics">
            <div>
              <span>Registered Services</span>
              <strong>
                {summary?.service_count ?? services.length}
              </strong>
            </div>

            <div>
              <span>Dependencies</span>
              <strong>{summary?.dependency_count ?? "—"}</strong>
            </div>

            <div>
              <span>Potential Failure Points</span>
              <strong>
                {summary?.potential_single_points_of_failure ?? "—"}
              </strong>
            </div>

            <div>
              <span>Highest Exposure</span>
              <strong>
                {summary
                  ? `${summary.highest_exposure_score}/100`
                  : "—"}
              </strong>
            </div>
          </div>

          {summary && (
            <div className="report-metrics">
              <div>
                <span>Critical Exposure Services</span>
                <strong>{summary.critical_exposure_services}</strong>
              </div>

              <div>
                <span>High Exposure Services</span>
                <strong>{summary.high_exposure_services}</strong>
              </div>

              <div>
                <span>Configured Regions</span>
                <strong>{summary.region_count ?? regions.length}</strong>
              </div>

              <div>
                <span>Unassigned Services</span>
                <strong>{summary.unassigned_service_count ?? 0}</strong>
              </div>
            </div>
          )}

          <div className="report-section">
            <h3>Regional Risk Concentration</h3>

            <p className="report-muted">
              Risk density is the percentage of assigned services in a
              region with an exposure score of 60 or higher. It is a
              configuration-based concentration indicator, not a
              regional failure probability.
            </p>

            {highestRiskRegion && (
              <article className="report-finding">
                <div className="report-finding-top">
                  <strong>
                    Highest density: {highestRiskRegion.name} (
                    {highestRiskRegion.code})
                  </strong>

                  <span
                    className={`report-priority priority-${priorityClass(
                      highestRiskRegion.risk_level
                    )}`}
                  >
                    {highestRiskRegion.risk_density_score}%
                  </span>
                </div>

                <p>
                  Average exposure: {highestRiskRegion.average_exposure_score}/100
                  {" · "}
                  Maximum exposure: {highestRiskRegion.highest_exposure_score}/100
                  {" · "}
                  {highestRiskRegion.risk_level} risk level
                </p>
              </article>
            )}

            {regions.length > 0 ? (
              <div className="report-table-wrap">
                <table className="report-table">
                  <thead>
                    <tr>
                      <th>Region</th>
                      <th>Status</th>
                      <th>Services</th>
                      <th>Critical</th>
                      <th>High</th>
                      <th>Average</th>
                      <th>Maximum</th>
                      <th>Risk Density</th>
                    </tr>
                  </thead>

                  <tbody>
                    {regions.map((region) => (
                      <tr key={region.id}>
                        <td>
                          <strong>{region.name}</strong>
                          <br />
                          <small>{region.code}</small>
                        </td>
                        <td>{formatLabel(region.status)}</td>
                        <td>{region.assigned_service_count}</td>
                        <td>{region.critical_exposure_service_count}</td>
                        <td>{region.high_exposure_service_count}</td>
                        <td>{region.average_exposure_score}/100</td>
                        <td>{region.highest_exposure_score}/100</td>
                        <td>
                          <strong>{region.risk_density_score}%</strong>
                          <br />
                          <small>{formatLabel(region.risk_level)}</small>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="report-muted">
                No configured regions are available for regional analysis.
              </p>
            )}

            {unassignedServices.length > 0 && (
              <>
                <h4>Services Without Region Assignment</h4>

                <div className="report-table-wrap">
                  <table className="report-table">
                    <thead>
                      <tr>
                        <th>Service</th>
                        <th>Exposure</th>
                        <th>Level</th>
                      </tr>
                    </thead>

                    <tbody>
                      {unassignedServices.map((item) => (
                        <tr key={item.service}>
                          <td>{item.service}</td>
                          <td>
                            {item.resilience_exposure_score}/100
                          </td>
                          <td>{formatLabel(item.exposure_level)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>

          <div className="report-section">
            <h3>Key Findings</h3>

            {findings.length > 0 ? (
              <div className="report-findings">
                {findings.map((finding, index) => (
                  <article
                    className="report-finding"
                    key={`${finding.service ?? finding.region?.id ?? finding.type}-${finding.type}-${index}`}
                  >
                    <div className="report-finding-top">
                      <strong>
                        {finding.service ??
                          (finding.region
                            ? `Region: ${finding.region.name ?? finding.region.code ?? "Regional finding"}`
                            : formatLabel(finding.type))}
                      </strong>

                      <span
                        className={`report-priority priority-${priorityClass(
                          finding.severity
                        )}`}
                      >
                        {getSeverityLabel(finding.severity)}
                      </span>
                    </div>

                    <p>{finding.description}</p>

                    <small>
                      Finding type: {formatLabel(finding.type)}
                      {" · "}
                      Exposure score: {finding.exposure_score}/100
                      {finding.risk_density_score != null
                        ? ` · Risk density: ${finding.risk_density_score}%`
                        : ""}
                    </small>
                  </article>
                ))}
              </div>
            ) : (
              <p className="report-muted">
                No findings were generated for this assessment.
              </p>
            )}
          </div>

          <div className="report-section">
            <h3>Service Assessment</h3>

            <div className="report-table-wrap">
              <table className="report-table">
                <thead>
                  <tr>
                    <th>Service</th>
                    <th>Region</th>
                    <th>Criticality</th>
                    <th>Exposure</th>
                    <th>Dependents</th>
                    <th>Downstream Impact</th>
                    <th>Potential SPOF</th>
                  </tr>
                </thead>

                <tbody>
                  {services.map((service) => (
                    <tr key={service.service}>
                      <td>{service.service}</td>
                      <td>
                        {service.region?.name
                          ? `${service.region.name} (${service.region.code})`
                          : "Unassigned"}
                      </td>
                      <td>{service.criticality_score}/100</td>
                      <td>
                        {service.resilience_exposure_score}/100
                      </td>
                      <td>{service.direct_dependents}</td>
                      <td>{service.downstream_impact_count}</td>
                      <td>
                        {service.potential_single_point_of_failure
                          ? "Potential"
                          : "Not identified"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {services.length === 0 && (
              <p className="report-muted">
                No service assessment records are available.
              </p>
            )}
          </div>

          <div className="report-section">
            <h3>Recommended Improvements</h3>

            {recommendations.length > 0 ? (
              <div className="report-recommendations">
                {recommendations.map((item, index) => (
                  <article
                    className="report-recommendation"
                    key={`${item.service}-${index}`}
                  >
                    <div>
                      <strong>{item.service}</strong>

                      <span
                        className={`report-priority priority-${priorityClass(
                          item.priority
                        )}`}
                      >
                        {getSeverityLabel(item.priority)}
                      </span>
                    </div>

                    <p>{item.recommendation}</p>
                  </article>
                ))}
              </div>
            ) : (
              <p className="report-muted">
                No recommendations were generated.
              </p>
            )}
          </div>

          <div className="report-section report-limitations">
            <h3>Scope and Limitations</h3>

            {limitations.length > 0 ? (
              <ul>
                {limitations.map((item, index) => (
                  <li key={`${index}-${item}`}>{item}</li>
                ))}
              </ul>
            ) : (
              <ul>
                <li>
                  This is a configuration-based prototype assessment.
                </li>
                <li>
                  Assessment inputs come from tenant service inventory
                  and configured dependency records.
                </li>
                <li>
                  No live infrastructure or backup systems were inspected.
                </li>
                <li>
                  Scores are heuristic indicators, not verified production
                  measurements.
                </li>
                <li>
                  Actual customer assessments require authorization and
                  project-specific validation.
                </li>
              </ul>
            )}

            {report.assessment_basis && (
              <p>
                <strong>Assessment basis:</strong>{" "}
                {formatLabel(report.assessment_basis)}
              </p>
            )}

            {report.execution_mode && (
              <p>
                <strong>Execution mode:</strong>{" "}
                {formatLabel(report.execution_mode)}
              </p>
            )}
          </div>

          <div className="report-footer">
            <strong>RecoverAI</strong>

            <span>
              Engineering & Consulting Initiative ·
              Recommendation-only prototype
            </span>
          </div>
        </div>
      )}
    </section>
  );
}
