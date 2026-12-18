import type {
  RegulatoryChange,
  AffectedClause,
  ImpactedPolicy,
  AuditEntry,
} from "./types";

/**
 * Demo dataset for RBI KYC Master Direction amendments.
 * Clearly labeled as demo data - replace with real API endpoints in production.
 */

export const DEMO_DATASET_LABEL = "Demo Dataset — RBI KYC Master Direction (2024)";

export const demoRegulatoryChanges: RegulatoryChange[] = [
  {
    id: "rc-001",
    amendmentId: "RBI/2024-25/112 DBR.No.BP.BC.23/21.04.048/2024-25",
    title: "Master Direction — KYC Amendment: Periodic Updation & V-CIP",
    description:
      "Amends the Master Direction on KYC to introduce revised periodic updation timelines for high-risk customers and formalize Video-based Customer Identification Process (V-CIP) requirements.",
    effectiveDate: "2025-04-01",
    versionFrom: "v2.4",
    versionTo: "v2.5",
    status: "pending",
    affectedClauseCount: 4,
    createdAt: "2025-01-15T10:30:00Z",
    updatedAt: "2025-01-15T10:30:00Z",
    affectedClauses: [
      {
        id: "cl-001",
        clauseRef: "§ 16(a)",
        clauseTitle: "Periodic Updation — High Risk Customers",
        oldText: "High risk customers shall update KYC at least once every two years from the date of opening of account / last updation.",
        newText: "High risk customers shall update KYC at least once every twelve months from the date of opening of account / last updation. The periodicity shall be reduced to six months for customers classified under 'Very High Risk' category as per the bank's internal risk assessment.",
        changeType: "modified",
        status: "pending",
        confidence: "high",
        confidenceScore: 0.94,
        impactedPolicies: [
          {
            id: "pol-001",
            policyTitle: "Internal KYC SOP",
            clausePath: "§ 4.2 — Periodic Review Timelines",
            rationale:
              "The amendment reduces the periodic updation window for high-risk customers from 24 months to 12 months, and introduces a new 6-month requirement for 'Very High Risk' category. Internal SOP §4.2 currently references the old 24-month cycle and must be updated.",
            confidence: "high",
            confidenceScore: 0.96,
            status: "pending",
          },
          {
            id: "pol-002",
            policyTitle: "Customer Risk Classification Policy",
            clausePath: "§ 3.1 — Risk Categories",
            rationale:
              "The amendment introduces a new 'Very High Risk' customer category with a 6-month updation requirement. The current policy only defines Low/Medium/High risk tiers and lacks this classification.",
            confidence: "medium",
            confidenceScore: 0.78,
            status: "pending",
          },
        ],
      },
      {
        id: "cl-002",
        clauseRef: "§ 18",
        clauseTitle: "Video-based Customer Identification Process (V-CIP)",
        oldText: "Banks may undertake V-CIP for individual customers as per the procedure specified in Annex III.",
        newText: "Banks shall offer V-CIP as a mandatory channel for individual customer onboarding. The V-CIP process shall comply with the enhanced technical standards specified in Annex III-A, including: (a) real-time liveness detection with ISO 30107-3 compliant presentation attack detection; (b) geolocation verification within India; (c) encrypted recording retention for 5 years; (d) AI-assisted document verification with audit trail.",
        changeType: "modified",
        status: "pending",
        confidence: "high",
        confidenceScore: 0.91,
        impactedPolicies: [
          {
            id: "pol-003",
            policyTitle: "Digital Onboarding Policy",
            clausePath: "§ 5.3 — V-CIP Technical Standards",
            rationale:
              "The amendment makes V-CIP mandatory (not optional) and specifies new technical requirements: ISO 30107-3 compliant liveness detection, geolocation verification, 5-year encrypted recording retention, and AI-assisted document verification. Current policy §5.3 references the old optional framework.",
            confidence: "high",
            confidenceScore: 0.93,
            status: "pending",
          },
          {
            id: "pol-004",
            policyTitle: "Data Retention & Privacy Policy",
            clausePath: "§ 7.2 — Recording Retention",
            rationale:
              "New requirement for 5-year encrypted retention of V-CIP recordings. Current policy retains recordings for 2 years without encryption mandate.",
            confidence: "medium",
            confidenceScore: 0.82,
            status: "pending",
          },
        ],
      },
      {
        id: "cl-003",
        clauseRef: "§ 22(b)",
        clauseTitle: "Beneficial Ownership — Threshold Reduction",
        oldText: "Beneficial owner means the natural person who ultimately owns or controls a client and/or the person on whose behalf a transaction is being conducted, and includes a person who exercises ultimate effective control over a juridical person through ownership of more than 25% of shares or voting rights.",
        newText: "Beneficial owner means the natural person who ultimately owns or controls a client and/or the person on whose behalf a transaction is being conducted, and includes a person who exercises ultimate effective control over a juridical person through ownership of more than 10% of shares or voting rights, or through other means including voting agreements, contractual arrangements, or power of attorney.",
        changeType: "modified",
        status: "pending",
        confidence: "high",
        confidenceScore: 0.89,
        impactedPolicies: [
          {
            id: "pol-005",
            policyTitle: "Beneficial Ownership Identification Policy",
            clausePath: "§ 2.1 — Ownership Threshold",
            rationale:
              "The beneficial ownership threshold is reduced from 25% to 10%, and the definition is expanded to include control through voting agreements, contractual arrangements, or power of attorney. Policy §2.1 must be updated to reflect the new threshold and expanded control mechanisms.",
            confidence: "high",
            confidenceScore: 0.95,
            status: "pending",
          },
        ],
      },
      {
        id: "cl-004",
        clauseRef: "§ 28",
        clauseTitle: "Central KYC Records Registry (CKYCR) — Mandatory Upload",
        oldText: "Banks shall upload KYC records to CKYCR within 10 days of account opening or KYC updation.",
        newText: "Banks shall upload KYC records to CKYCR within 3 business days of account opening or KYC updation. Failed uploads must be retried within 24 hours with escalation to compliance officer after 3 consecutive failures.",
        changeType: "modified",
        status: "pending",
        confidence: "medium",
        confidenceScore: 0.76,
        impactedPolicies: [
          {
            id: "pol-006",
            policyTitle: "CKYCR Operations Manual",
            clausePath: "§ 6.1 — Upload Timelines & Escalation",
            rationale:
              "Upload window reduced from 10 calendar days to 3 business days. New requirements for retry logic (24 hours) and escalation after 3 failures. Current manual §6.1 has no retry/escalation procedure.",
            confidence: "medium",
            confidenceScore: 0.81,
            status: "pending",
          },
        ],
      },
    ],
  },
  {
    id: "rc-002",
    amendmentId: "RBI/2024-25/89 DBR.No.BP.BC.18/21.04.048/2024-25",
    title: "Master Direction — KYC Amendment: PEPs & Correspondent Banking",
    description:
      "Introduces enhanced due diligence requirements for Politically Exposed Persons (PEPs) and strengthens correspondent banking KYC standards.",
    effectiveDate: "2025-07-01",
    versionFrom: "v2.4",
    versionTo: "v2.5",
    status: "confirmed",
    affectedClauseCount: 2,
    createdAt: "2024-11-20T14:00:00Z",
    updatedAt: "2024-12-10T09:15:00Z",
    affectedClauses: [
      {
        id: "cl-005",
        clauseRef: "§ 14(c)",
        clauseTitle: "Politically Exposed Persons — Enhanced Due Diligence",
        oldText: "Banks shall apply enhanced due diligence measures for PEPs including senior management approval for establishing business relationships.",
        newText: "Banks shall apply enhanced due diligence measures for PEPs including: (a) senior management approval for establishing and continuing business relationships; (b) enhanced ongoing monitoring with at least quarterly reviews; (c) source of wealth and source of funds verification; (d) inclusion of family members and close associates in PEP definition.",
        changeType: "modified",
        status: "confirmed",
        confidence: "high",
        confidenceScore: 0.97,
        confirmedAt: "2024-12-05T11:30:00Z",
        confirmedBy: "Compliance Lead — A. Sharma",
        impactedPolicies: [
          {
            id: "pol-007",
            policyTitle: "PEP & Sanctions Screening Policy",
            clausePath: "§ 4.1 — Enhanced Due Diligence Measures",
            rationale:
              "Amendment adds quarterly review requirement, explicit SoW/SoF verification, and expands PEP definition to family members and close associates. Policy §4.1 updated to reflect all four new requirements.",
            confidence: "high",
            confidenceScore: 0.96,
            status: "confirmed",
          },
        ],
      },
      {
        id: "cl-006",
        clauseRef: "§ 31",
        clauseTitle: "Correspondent Banking — KYC Standards",
        oldText: "Banks shall not enter into correspondent banking relationships without adequate KYC of the respondent bank.",
        newText: "Banks shall not enter into or continue correspondent banking relationships without: (a) comprehensive KYC of the respondent bank including ownership structure and beneficial owners; (b) assessment of respondent bank's AML/CFT controls; (c) written approval from designated senior management; (d) ongoing monitoring with annual reassessment.",
        changeType: "modified",
        status: "confirmed",
        confidence: "high",
        confidenceScore: 0.93,
        confirmedAt: "2024-12-08T16:45:00Z",
        confirmedBy: "Head of Correspondent Banking — R. Iyer",
        impactedPolicies: [
          {
            id: "pol-008",
            policyTitle: "Correspondent Banking Policy",
            clausePath: "§ 3.2 — Onboarding & Ongoing Monitoring",
            rationale:
              "New requirements for beneficial ownership disclosure, AML/CFT control assessment, written senior management approval, and annual reassessment. Policy §3.2 updated with new onboarding checklist and annual review calendar.",
            confidence: "high",
            confidenceScore: 0.94,
            status: "confirmed",
          },
        ],
      },
    ],
  },
  {
    id: "rc-003",
    amendmentId: "RBI/2024-25/156 DBR.No.BP.BC.31/21.04.048/2024-25",
    title: "Master Direction — KYC Amendment: Non-Face-to-Face Channels",
    description:
      "Clarifies and tightens requirements for non-face-to-face customer onboarding, including digital identity verification standards.",
    effectiveDate: "2025-10-01",
    versionFrom: "v2.4",
    versionTo: "v2.5",
    status: "partially-dismissed",
    affectedClauseCount: 1,
    createdAt: "2025-02-10T09:00:00Z",
    updatedAt: "2025-02-20T13:20:00Z",
    affectedClauses: [
      {
        id: "cl-007",
        clauseRef: "§ 19",
        clauseTitle: "Non-Face-to-Face Onboarding — Digital Identity Verification",
        oldText: "Banks may use Aadhaar-based e-KYC or other digital identity verification methods approved by the Government of India for non-face-to-face onboarding.",
        newText: "Banks shall use only the following digital identity verification methods for non-face-to-face onboarding: (a) Aadhaar-based e-KYC with OTP or biometric authentication; (b) DigiLocker-based document verification; (c) Video-based Customer Identification Process (V-CIP) as per §18; (d) Any other method specifically approved by RBI. Use of third-party identity verification services without RBI approval is prohibited.",
        changeType: "modified",
        status: "dismissed",
        confidence: "low",
        confidenceScore: 0.45,
        dismissedAt: "2025-02-18T10:15:00Z",
        impactedPolicies: [
          {
            id: "pol-009",
            policyTitle: "Digital Identity Verification Policy",
            clausePath: "§ 2.3 — Approved Methods",
            rationale:
              "Proposed amendment restricts methods to only RBI-approved channels. However, legal review determined this clause conflicts with existing DPDP Act provisions and the bank's current third-party vendor contracts. Dismissed pending regulatory clarification.",
            confidence: "low",
            confidenceScore: 0.42,
            status: "dismissed",
          },
        ],
      },
    ],
  },
];

export const demoAuditEntries: AuditEntry[] = [
  {
    id: "audit-001",
    timestamp: "2025-01-15T10:30:00Z",
    actor: "Automated Diff Engine",
    action: "diff-generated",
    targetType: "clause",
    targetId: "cl-001",
    targetRef: "§ 16(a) — Periodic Updation",
    details: "Detected amendment in RBI/2024-25/112: Periodic updation timeline reduced from 24 to 12 months for high-risk customers; new 6-month requirement for 'Very High Risk' category introduced.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
  {
    id: "audit-002",
    timestamp: "2025-01-15T10:30:00Z",
    actor: "Automated Diff Engine",
    action: "diff-generated",
    targetType: "clause",
    targetId: "cl-002",
    targetRef: "§ 18 — V-CIP",
    details: "Detected amendment in RBI/2024-25/112: V-CIP made mandatory; new technical standards including ISO 30107-3 liveness detection, geolocation verification, 5-year encrypted recording retention.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
  {
    id: "audit-003",
    timestamp: "2025-01-15T10:30:00Z",
    actor: "Automated Diff Engine",
    action: "diff-generated",
    targetType: "clause",
    targetId: "cl-003",
    targetRef: "§ 22(b) — Beneficial Ownership",
    details: "Detected amendment in RBI/2024-25/112: Beneficial ownership threshold reduced from 25% to 10%; definition expanded to include voting agreements, contractual arrangements, power of attorney.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
  {
    id: "audit-004",
    timestamp: "2025-01-15T10:30:00Z",
    actor: "Automated Diff Engine",
    action: "diff-generated",
    targetType: "clause",
    targetId: "cl-004",
    targetRef: "§ 28 — CKYCR Upload",
    details: "Detected amendment in RBI/2024-25/112: CKYCR upload window reduced from 10 calendar days to 3 business days; retry/escalation requirements added.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
  {
    id: "audit-005",
    timestamp: "2024-11-20T14:00:00Z",
    actor: "Automated Diff Engine",
    action: "diff-generated",
    targetType: "clause",
    targetId: "cl-005",
    targetRef: "§ 14(c) — PEP Enhanced DD",
    details: "Detected amendment in RBI/2024-25/89: Quarterly reviews, SoW/SoF verification, family members/close associates added to PEP definition.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
  {
    id: "audit-006",
    timestamp: "2024-11-20T14:00:00Z",
    actor: "Automated Diff Engine",
    action: "diff-generated",
    targetType: "clause",
    targetId: "cl-006",
    targetRef: "§ 31 — Correspondent Banking",
    details: "Detected amendment in RBI/2024-25/89: Beneficial ownership disclosure, AML/CFT assessment, written approval, annual reassessment requirements added.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
  {
    id: "audit-007",
    timestamp: "2024-12-05T11:30:00Z",
    actor: "Compliance Lead — A. Sharma",
    action: "confirmed",
    targetType: "clause",
    targetId: "cl-005",
    targetRef: "§ 14(c) — PEP Enhanced DD",
    details: "Confirmed impact on Internal PEP & Sanctions Screening Policy §4.1. Policy updated with quarterly review calendar, SoW/SoF verification checklist, and expanded PEP definition.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
  {
    id: "audit-008",
    timestamp: "2024-12-08T16:45:00Z",
    actor: "Head of Correspondent Banking — R. Iyer",
    action: "confirmed",
    targetType: "clause",
    targetId: "cl-006",
    targetRef: "§ 31 — Correspondent Banking",
    details: "Confirmed impact on Correspondent Banking Policy §3.2. New onboarding checklist and annual review calendar implemented.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
  {
    id: "audit-009",
    timestamp: "2025-02-10T09:00:00Z",
    actor: "Automated Diff Engine",
    action: "diff-generated",
    targetType: "clause",
    targetId: "cl-007",
    targetRef: "§ 19 — Non-F2F Onboarding",
    details: "Detected amendment in RBI/2024-25/156: Restricts digital identity methods to RBI-approved channels only; prohibits unapproved third-party services.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
  {
    id: "audit-010",
    timestamp: "2025-02-18T10:15:00Z",
    actor: "Legal Counsel — P. Mehta",
    action: "dismissed",
    targetType: "clause",
    targetId: "cl-007",
    targetRef: "§ 19 — Non-F2F Onboarding",
    details: "Dismissed pending regulatory clarification. Clause conflicts with DPDP Act provisions and existing third-party vendor contracts. Escalated to RBI for interpretation.",
    versionFrom: "v2.4",
    versionTo: "v2.5",
  },
];

export function getRegulatoryChangeById(id: string): RegulatoryChange | undefined {
  return demoRegulatoryChanges.find((rc) => rc.id === id);
}

export function getAffectedClauseById(changeId: string, clauseId: string): AffectedClause | undefined {
  const change = getRegulatoryChangeById(changeId);
  return change?.affectedClauses.find((cl) => cl.id === clauseId);
}

export function getImpactedPolicyById(changeId: string, clauseId: string, policyId: string): ImpactedPolicy | undefined {
  const clause = getAffectedClauseById(changeId, clauseId);
  return clause?.impactedPolicies.find((pol) => pol.id === policyId);
}

export function getAuditEntriesForClause(changeId: string, clauseId: string): AuditEntry[] {
  return demoAuditEntries.filter(
    (entry) => entry.targetId === clauseId || (entry.targetType === "policy" && entry.targetId === clauseId)
  );
}

export function getAllAuditEntries(): AuditEntry[] {
  return [...demoAuditEntries].sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime());
}