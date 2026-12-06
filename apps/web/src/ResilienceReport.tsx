
import { useCallback, useEffect, useState } from "react";
import { apiRequest, downloadProtectedFile } from "./api";
import "./ResilienceReport.css";

type Finding = {
  type: string;
  severity: string;
  service: string;
  exposure_score: number;
  description: string;
};

type Recommendation = {
  service: string;
  priority: string;
  recommendation: string;
};

type ServiceAssessment = {
  service: string;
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
    potential_single_points_of_failure: number;
    critical_exposure_services: number;
    high_exposure_services: number;
    highest_exposure_score: number;
    summary: string;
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
            inventory, configured dependencies, and declared criticality.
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
            </div>
          )}

          <div className="report-section">
            <h3>Key Findings</h3>

            {findings.length > 0 ? (
              <div className="report-findings">
                {findings.map((finding, index) => (
                  <article
                    className="report-finding"
                    key={`${finding.service}-${finding.type}-${index}`}
                  >
                    <div className="report-finding-top">
                      <strong>{finding.service}</strong>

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
