
import { useEffect, useMemo, useState } from "react";
import { apiRequest } from "./api";

type Region = {
  id: string;
  name: string;
  code?: string;
  status: string;
  recovery_mode?: string;
};

type Service = {
  id: string;
  name: string;
  region_id?: string | null;
};

type ChecklistItem = {
  key: string;
  confirmed?: boolean;
  approved?: boolean;
  status: string;
};

type DecisionResult = {
  governance_method: string;
  action: "failover" | "failback";
  decision_status: "blocked" | "eligible_for_human_review";
  summary: string;
  source_region: { id?: string; name?: string; status: string };
  target_region: {
    id?: string;
    name?: string;
    status: string;
    recovery_mode?: string;
  };
  affected_service_count: number;
  evidence_checklist: ChecklistItem[];
  approval_checklist: ChecklistItem[];
  blockers: string[];
  warnings: string[];
  human_review_required: boolean;
  operational_readiness_verified: boolean;
  evidence_independently_verified: boolean;
  infrastructure_execution_available: boolean;
  execution_authorized: boolean;
  failover_executed: boolean;
  failback_executed: boolean;
  infrastructure_modified: boolean;
  limitations: string[];
};

type EvidenceItem = readonly [key: string, label: string];

const FAILOVER_EVIDENCE = [
  ["replication_verified", "Replication status has been verified"],
  ["capacity_verified", "Target capacity has been verified"],
  ["dependency_validation_passed", "Service dependencies have been validated"],
  ["monitoring_verified", "Monitoring coverage has been verified"],
  ["rollback_plan_verified", "Rollback plan has been reviewed"],
] as const;

const FAILBACK_EVIDENCE = [
  ["incident_resolved", "The original incident has been resolved"],
  ["source_region_stable", "The returning region is stable"],
  ["replication_resynchronized", "Replication has been resynchronized"],
  ["capacity_verified", "Required capacity has been verified"],
  ["dependency_validation_passed", "Service dependencies have been validated"],
  ["monitoring_verified", "Monitoring coverage has been verified"],
  ["rollback_plan_verified", "Rollback plan has been reviewed"],
] as const;

const APPROVALS = [
  ["technical_owner_approved", "Technical owner"],
  ["business_owner_approved", "Business owner"],
  ["incident_commander_approved", "Incident commander"],
] as const;

function readableKey(value: string) {
  return value.replaceAll("_", " ");
}

export default function RegionalRecoveryGovernance() {
  const [regions, setRegions] = useState<Region[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [action, setAction] = useState<"failover" | "failback">("failover");
  const [sourceRegionId, setSourceRegionId] = useState("");
  const [targetRegionId, setTargetRegionId] = useState("");
  const [selectedServiceIds, setSelectedServiceIds] = useState<string[]>([]);
  const [evidence, setEvidence] = useState<Record<string, boolean>>({});
  const [approvals, setApprovals] = useState<Record<string, boolean>>({});
  const [result, setResult] = useState<DecisionResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadInventory() {
      try {
        setLoading(true);
        setError("");

        const [regionData, serviceData] = await Promise.all([
          apiRequest<Region[]>("/regions"),
          apiRequest<Service[]>("/inventory/services"),
        ]);

        if (!active) return;

        setRegions(regionData);
        setServices(serviceData);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to load regions and services."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadInventory();

    return () => {
      active = false;
    };
  }, []);

  const sourceRegion = regions.find((region) => region.id === sourceRegionId);
  const targetRegion = regions.find((region) => region.id === targetRegionId);

  const availableEvidence = useMemo((): EvidenceItem[] => {
    const items: EvidenceItem[] = [
      ...(action === "failover" ? FAILOVER_EVIDENCE : FAILBACK_EVIDENCE),
    ];

    if (
      action === "failover" &&
      ["pilot-light", "backup-restore"].includes(
        targetRegion?.recovery_mode?.toLowerCase() ?? ""
      )
    ) {
      items.push([
        "backup_verified",
        "Backup integrity has been verified",
      ]);
    }

    return items;
  }, [action, targetRegion?.recovery_mode]);

  function toggleService(serviceId: string) {
    setSelectedServiceIds((current) =>
      current.includes(serviceId)
        ? current.filter((id) => id !== serviceId)
        : [...current, serviceId]
    );
    setResult(null);
  }

  function resetChecks() {
    setEvidence({});
    setApprovals({});
    setResult(null);
  }

  async function evaluateDecision(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setResult(null);

    if (!sourceRegionId || !targetRegionId) {
      setError("Select both a source region and a target region.");
      return;
    }

    if (sourceRegionId === targetRegionId) {
      setError("Source and target regions must be different.");
      return;
    }

    if (selectedServiceIds.length === 0) {
      setError("Select at least one affected service.");
      return;
    }

    try {
      setSaving(true);

      const response = await apiRequest<DecisionResult>(
        "/regions/recovery-decision",
        {
          method: "POST",
          body: JSON.stringify({
            action,
            source_region_id: sourceRegionId,
            target_region_id: targetRegionId,
            affected_service_ids: selectedServiceIds,
            evidence,
            approvals,
          }),
        }
      );

      setResult(response);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to evaluate the recovery proposal."
      );
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <section className="panel" aria-live="polite">
        <h2>Regional Recovery Governance</h2>
        <p>Loading configured regions and services...</p>
      </section>
    );
  }

  return (
    <div aria-busy={saving}>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Regional Recovery Governance</h2>
            <p>
              Assess failover and failback proposals against declared
              prerequisites and human approval requirements.
            </p>
          </div>
          <span className="count-badge">DECISION REVIEW</span>
        </div>

        <div className="error-message" role="note">
          This is a governance assessment only. Evidence and approvals are
          user-supplied attestations, not independently verified facts.
          No infrastructure operation is executed.
        </div>

        <form onSubmit={evaluateDecision}>
          <div className="form-grid">
            <label>
              Recovery action
              <select
                value={action}
                onChange={(event) => {
                  setAction(event.target.value as "failover" | "failback");
                  resetChecks();
                }}
              >
                <option value="failover">Failover proposal</option>
                <option value="failback">Failback proposal</option>
              </select>
            </label>

            <label>
              Source region
              <select
                value={sourceRegionId}
                onChange={(event) => {
                  setSourceRegionId(event.target.value);
                  setResult(null);
                }}
                required
              >
                <option value="">Select source region</option>
                {regions.map((region) => (
                  <option key={region.id} value={region.id}>
                    {region.name} ({region.status})
                  </option>
                ))}
              </select>
            </label>

            <label>
              Target region
              <select
                value={targetRegionId}
                onChange={(event) => {
                  setTargetRegionId(event.target.value);
                  setResult(null);
                }}
                required
              >
                <option value="">Select target region</option>
                {regions.map((region) => (
                  <option key={region.id} value={region.id}>
                    {region.name} — {region.recovery_mode ?? "mode unspecified"}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {sourceRegion && targetRegion && (
            <p className="metric-note">
              Proposed direction: {sourceRegion.name} ({sourceRegion.status})
              {" → "}
              {targetRegion.name} ({targetRegion.status})
            </p>
          )}

          <div className="section-heading">
            <h3>Affected services</h3>
            <span className="count-badge">
              {selectedServiceIds.length} SELECTED
            </span>
          </div>

          <div className="form-grid">
            {services.map((service) => (
              <label key={service.id} className="checkbox-row">
                <input
                  type="checkbox"
                  checked={selectedServiceIds.includes(service.id)}
                  onChange={() => toggleService(service.id)}
                />
                <span>
                  {service.name}
                  <small>
                    {service.region_id
                      ? regions.find((region) => region.id === service.region_id)
                          ?.name ?? "Assigned region unavailable"
                      : "Unassigned region"}
                  </small>
                </span>
              </label>
            ))}
          </div>

          {services.length === 0 && (
            <p>No registered services were found.</p>
          )}

          <div className="section-heading">
            <h3>Evidence attestations</h3>
          </div>
          <p className="metric-note">
            Mark an item only after the responsible team has checked it.
          </p>

          <div className="form-grid">
            {availableEvidence.map(([key, label]) => (
              <label key={key} className="checkbox-row">
                <input
                  type="checkbox"
                  checked={evidence[key] === true}
                  onChange={(event) => {
                    setEvidence((current) => ({
                      ...current,
                      [key]: event.target.checked,
                    }));
                    setResult(null);
                  }}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>

          <div className="section-heading">
            <h3>Required human approvals</h3>
          </div>
          <div className="form-grid">
            {APPROVALS.map(([key, label]) => (
              <label key={key} className="checkbox-row">
                <input
                  type="checkbox"
                  checked={approvals[key] === true}
                  onChange={(event) => {
                    setApprovals((current) => ({
                      ...current,
                      [key]: event.target.checked,
                    }));
                    setResult(null);
                  }}
                />
                <span>{label} approval recorded</span>
              </label>
            ))}
          </div>

          <button
            type="submit"
            disabled={
              saving ||
              regions.length < 2 ||
              services.length === 0 ||
              selectedServiceIds.length === 0
            }
          >
            {saving ? "Evaluating..." : "Evaluate recovery proposal"}
          </button>
        </form>

        {error && (
          <div className="error-message" role="alert">
            {error}
          </div>
        )}
      </section>

      {result && (
        <section className="panel" aria-live="polite">
          <div className="panel-heading">
            <div>
              <h2>Decision assessment</h2>
              <p>{result.summary}</p>
            </div>
            <span className="count-badge">
              {result.decision_status === "blocked"
                ? "BLOCKED"
                : "HUMAN REVIEW"}
            </span>
          </div>

          <div className="metric-grid">
            <div className="metric-card">
              <span className="metric-label">DECISION STATUS</span>
              <strong>{readableKey(result.decision_status)}</strong>
            </div>
            <div className="metric-card">
              <span className="metric-label">AFFECTED SERVICES</span>
              <strong>{result.affected_service_count}</strong>
            </div>
            <div className="metric-card">
              <span className="metric-label">BLOCKERS</span>
              <strong>{result.blockers.length}</strong>
            </div>
          </div>

          <h3>Blocking requirements</h3>
          {result.blockers.length > 0 ? (
            <ul>
              {result.blockers.map((item, index) => (
                <li key={`${index}-${item}`}>{item}</li>
              ))}
            </ul>
          ) : (
            <p>No configured governance blockers were returned.</p>
          )}

          {result.warnings.length > 0 && (
            <>
              <h3>Warnings</h3>
              <ul>
                {result.warnings.map((item, index) => (
                  <li key={`${index}-${item}`}>{item}</li>
                ))}
              </ul>
            </>
          )}

          <h3>Evidence checklist</h3>
          <ul>
            {result.evidence_checklist.map((item) => (
              <li key={item.key}>
                {readableKey(item.key)}: {item.status}
              </li>
            ))}
          </ul>

          <h3>Approval checklist</h3>
          <ul>
            {result.approval_checklist.map((item) => (
              <li key={item.key}>
                {readableKey(item.key)}: {item.status}
              </li>
            ))}
          </ul>

          <h3>Operational boundaries</h3>
          <ul>
            <li>Human review required: Yes</li>
            <li>Operational readiness independently verified: No</li>
            <li>Infrastructure execution available: No</li>
            <li>Failover or failback executed: No</li>
            <li>Infrastructure modified: No</li>
          </ul>

          <h3>Assessment limitations</h3>
          <ul>
            {result.limitations.map((item, index) => (
              <li key={`${index}-${item}`}>{item}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
