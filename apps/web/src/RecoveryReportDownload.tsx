
import { useState } from "react";
import { downloadProtectedFile } from "./api";

type Props = {
  incidentId: string;
  failedService: string;
};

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

export default function RecoveryReportDownload({
  incidentId,
  failedService,
}: Props) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function downloadReport() {
    const normalizedIncidentId = incidentId.trim();
    const normalizedService = failedService.trim();

    if (!normalizedIncidentId || !normalizedService) {
      setError("Incident ID and failed service are required.");
      setSuccess("");
      return;
    }

    try {
      setLoading(true);
      setError("");
      setSuccess("");

      const query = new URLSearchParams({
        failed_service: normalizedService,
      });

      const path =
        `/reports/incidents/${encodeURIComponent(
          normalizedIncidentId
        )}/recovery/pdf?${query.toString()}`;

      const blob = await downloadProtectedFile(path);

      if (blob.size === 0) {
        throw new Error("The generated PDF is empty.");
      }

      downloadBlob(
        blob,
        `RecoverAI-Recovery-${normalizedIncidentId}.pdf`
      );

      setSuccess("Recovery report download started.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Recovery report could not be downloaded."
      );
    } finally {
      setLoading(false);
    }
  }

  const disabled =
    loading || !incidentId.trim() || !failedService.trim();

  return (
    <div
      style={{
        display: "grid",
        gap: 8,
        justifyItems: "start",
      }}
    >
      <button
        type="button"
        onClick={() => void downloadReport()}
        disabled={disabled}
        aria-busy={loading}
        style={{
          background: disabled ? "#334155" : "#2563eb",
          color: "#ffffff",
          border: 0,
          borderRadius: 7,
          padding: "10px 14px",
          fontWeight: 600,
          cursor: disabled ? "not-allowed" : "pointer",
          opacity: disabled ? 0.7 : 1,
          transition: "background 150ms ease, opacity 150ms ease",
        }}
      >
        {loading
          ? "Preparing PDF..."
          : "Download Recovery Report PDF"}
      </button>

      {error && (
        <p
          role="alert"
          style={{
            color: "#fca5a5",
            fontSize: 12,
            margin: 0,
          }}
        >
          {error}
        </p>
      )}

      {success && (
        <p
          role="status"
          style={{
            color: "#86efac",
            fontSize: 12,
            margin: 0,
          }}
        >
          {success}
        </p>
      )}

      <small style={{ color: "#94a3b8", fontSize: 11 }}>
        Downloads a recommendation-only recovery report for the selected
        incident and failed service.
      </small>
    </div>
  );
}
