"""
generate_pdfs.py
Creates four synthetic supplier RFP PDFs using ReportLab.
Run once:
    python generate_pdfs.py
"""
from __future__ import annotations

import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "pdfs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

styles = getSampleStyleSheet()

def h1(text):  return Paragraph(text, ParagraphStyle("H1", parent=styles["Heading1"], fontSize=16, spaceAfter=6))
def h2(text):  return Paragraph(text, ParagraphStyle("H2", parent=styles["Heading2"], fontSize=13, spaceAfter=4))
def h3(text):  return Paragraph(text, ParagraphStyle("H3", parent=styles["Heading3"], fontSize=11, spaceAfter=3))
def body(text): return Paragraph(text, ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=14, spaceAfter=6))
def space(n=0.3): return Spacer(1, n * cm)
def hr(): return HRFlowable(width="100%", thickness=0.5, color=colors.grey, spaceAfter=6)


# ─────────────────────────────────────────────────────────────────────────────
# Supplier 1: Apex Systems  — strong tech + security; premium price; moderate timeline
# ─────────────────────────────────────────────────────────────────────────────
def build_apex():
    doc_path = os.path.join(OUTPUT_DIR, "Apex_Systems_RFP.pdf")
    doc = SimpleDocTemplate(doc_path, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    story = []
    story += [h1("REQUEST FOR PROPOSAL — ENTERPRISE DATA PLATFORM"), hr(),
              h1("PROPOSAL SUBMITTED BY: APEX SYSTEMS"), space()]

    story += [h2("1. Executive Summary"), body(
        "Apex Systems is pleased to submit this proposal for the Enterprise Data Platform modernisation "
        "initiative. With over 14 years of experience delivering mission-critical data infrastructure "
        "for Fortune 500 clients, we bring unmatched technical depth, a mature security posture, and "
        "an enterprise-grade delivery methodology. Our solution is cloud-native, API-first, and "
        "designed to scale to 50 million events per day from day one."
    ), body(
        "We understand the client requires a unified data lakehouse that integrates with 12 existing "
        "enterprise systems, complies with ISO 27001 and SOC 2 Type II, and can be fully operational "
        "within 9 months. Apex Systems delivers all three requirements, backed by a fixed-price commercial "
        "model and a 99.95% SLA."
    ), space()]

    story += [h2("2. Proposed Technical Solution"), body(
        "Our architecture leverages Apache Iceberg as the open table format on top of AWS S3, fronted "
        "by a Trino query engine cluster with read replicas for analytical workloads. Real-time ingestion "
        "is handled by Apache Kafka (MSK managed) with schema registry enforcement. The integration "
        "layer uses a proprietary REST-to-event bridge that connects to all 12 legacy systems via "
        "published OpenAPI 3.0 specifications."
    ), body(
        "Scalability is achieved through Kubernetes Horizontal Pod Autoscaling (HPA) and AWS Aurora "
        "Serverless v2 for transactional workloads. Our platform has been load-tested at 10x peak "
        "capacity with sub-200ms P99 query latency. All components are containerised with Helm charts "
        "for repeatable deployments across dev, staging, and production."
    ), body(
        "Machine learning pipelines are served through a feature store built on Tecton, enabling "
        "near-real-time feature computation. The data catalogue is powered by Apache Atlas with "
        "automated lineage tracking across all ingestion paths."
    ), space()]

    story += [h2("3. Implementation Plan"), body(
        "We propose a phased delivery over 9 months:"
    )]
    milestone_data = [
        ["Phase", "Duration", "Key Milestones", "Team"],
        ["Phase 1: Discovery & Design", "Weeks 1–5", "Architecture sign-off, API contracts, data model", "3 architects, 1 PM"],
        ["Phase 2: Core Build",         "Weeks 6–20", "Ingestion layer, storage, query engine live", "6 engineers, 2 QA"],
        ["Phase 3: Integration",        "Weeks 21–30", "All 12 system connectors, UAT", "4 engineers, 1 BA"],
        ["Phase 4: Go-Live & Handover", "Weeks 31–36", "Performance tuning, training, production cutover", "Full team"],
    ]
    tbl = Table(milestone_data, colWidths=[3.5*cm, 2.5*cm, 7*cm, 4*cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#003366")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTSIZE",   (0,0), (-1,-1), 8),
        ("GRID",       (0,0), (-1,-1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f0f4f8")]),
    ]))
    story += [tbl, space(), body(
        "Staffing: Our delivery team of 14 is pre-allocated for this engagement. The lead architect has "
        "delivered 6 comparable platforms. Risk mitigation includes weekly steering committee check-ins, "
        "a formal change-control process, and a 4-week buffer built into Phase 3."
    ), space()]

    story += [h2("4. Commercial Proposal"), body(
        "We propose a fixed-price engagement with transparent cost breakdown:"
    )]
    cost_data = [
        ["Item", "Unit", "Qty", "Unit Price (USD)", "Total (USD)"],
        ["Architecture & Design",    "Weeks", "5",  "$28,000", "$140,000"],
        ["Core Platform Build",      "Weeks", "15", "$42,000", "$630,000"],
        ["Integration Development",  "Weeks", "10", "$36,000", "$360,000"],
        ["Go-Live & Training",        "Weeks", "6",  "$24,000", "$144,000"],
        ["12-Month Premium Support",  "Year",  "1",  "$95,000", "$95,000"],
        ["",                          "",      "",   "TOTAL",   "$1,369,000"],
    ]
    cost_tbl = Table(cost_data, colWidths=[5*cm, 2*cm, 1.5*cm, 3.5*cm, 3.5*cm])
    cost_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#003366")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTSIZE",   (0,0), (-1,-1), 8),
        ("GRID",       (0,0), (-1,-1), 0.5, colors.grey),
        ("FONTNAME",   (0,-1), (-1,-1), "Helvetica-Bold"),
    ]))
    story += [cost_tbl, space(), body(
        "Assumptions: pricing is fixed for scope as defined. Change requests are scoped separately. "
        "Travel expenses are capped at $15,000 and itemised monthly. Currency is USD; invoicing is "
        "milestone-based with 30-day payment terms."
    ), space()]

    story += [h2("5. Security and Compliance"), body(
        "Apex Systems holds ISO 27001:2022 certification (Cert #IS-2024-00341, renewed March 2024) "
        "and SOC 2 Type II attestation covering Security, Availability, and Confidentiality trust "
        "service criteria. Our GDPR Data Processing Agreement is available as Appendix A."
    ), body(
        "Security controls include: end-to-end TLS 1.3 encryption, AES-256 encryption at rest, "
        "multi-factor authentication on all administrative interfaces, role-based access control (RBAC) "
        "enforced at the API layer, and automated vulnerability scanning in CI/CD. We conduct annual "
        "penetration tests (latest: January 2024; zero critical findings)."
    ), body(
        "Audit trails are immutable and stored in a tamper-evident log aggregator (AWS CloudTrail + "
        "Splunk). Data residency is configurable per region. Privacy impact assessments are completed "
        "for all new data flows before production deployment."
    ), space()]

    story += [h2("6. Support Model and Experience"), body(
        "We offer Premium Support (24/7/365) with a P1 response SLA of 15 minutes and a dedicated "
        "Customer Success Manager. Our support portal provides real-time incident tracking, knowledge "
        "base access, and monthly service reviews."
    ), body(
        "Relevant experience includes: Global Bank Corp (data lakehouse, 2022–2023, $1.8M); "
        "HealthNational Insurance (real-time claims platform, 2021–2022, $950K); "
        "RetailMax Group (unified commerce data platform, 2023, $2.1M). All three are available "
        "as references on request."
    )]
    doc.build(story)
    print(f"Created: {doc_path}")


# ─────────────────────────────────────────────────────────────────────────────
# Supplier 2: BrightPath Tech — lowest price, fastest; weak compliance, limited experience
# ─────────────────────────────────────────────────────────────────────────────
def build_brightpath():
    doc_path = os.path.join(OUTPUT_DIR, "BrightPath_Tech_RFP.pdf")
    doc = SimpleDocTemplate(doc_path, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    story = []
    story += [h1("REQUEST FOR PROPOSAL — ENTERPRISE DATA PLATFORM"), hr(),
              h1("PROPOSAL SUBMITTED BY: BRIGHTPATH TECH"), space()]

    story += [h2("1. Executive Summary"), body(
        "BrightPath Tech is a fast-growing technology company founded in 2019 specialising in "
        "affordable cloud data solutions for mid-market and enterprise clients. We deliver high-quality "
        "outcomes at competitive prices, with a strong focus on speed of delivery and modern tooling. "
        "This proposal outlines our approach to the Enterprise Data Platform, designed for delivery "
        "within 5 months at the lowest total cost in this procurement."
    ), body(
        "Our team of 8 engineers are experienced in Python-based ETL pipelines, PostgreSQL analytics, "
        "and AWS managed services. We have completed 3 data platform projects in the past 2 years "
        "and are eager to grow our reference portfolio."
    ), space()]

    story += [h2("2. Proposed Technical Solution"), body(
        "Our solution uses AWS Glue for data ingestion and transformation, Amazon Redshift as the "
        "primary analytics warehouse, and QuickSight for dashboards. Data is ingested via scheduled "
        "Glue jobs running hourly. We will build custom Python connectors for the legacy systems."
    ), body(
        "The architecture is straightforward and easy to maintain. We do not use Kafka or streaming "
        "as we believe batch processing meets the stated requirements. Scalability is handled by "
        "Redshift's elastic resize feature. All code is stored in GitHub with basic CI/CD via GitHub Actions."
    ), body(
        "Note: integration with some of the 12 legacy systems may require additional discovery work "
        "in Phase 1 as API documentation was not fully available in the RFP materials."
    ), space()]

    story += [h2("3. Implementation Plan"), body(
        "We propose delivery in 5 months across 3 phases:"
    )]
    milestone_data = [
        ["Phase", "Duration", "Deliverables"],
        ["Phase 1: Setup",      "Weeks 1–4",  "AWS environment, Glue jobs for 3 key sources"],
        ["Phase 2: Build",      "Weeks 5–14", "Redshift warehouse, remaining connectors, dashboards"],
        ["Phase 3: Testing & Launch", "Weeks 15–20", "UAT, bug fixes, production launch"],
    ]
    tbl = Table(milestone_data, colWidths=[4*cm, 3*cm, 10*cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#0066cc")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTSIZE",   (0,0), (-1,-1), 9),
        ("GRID",       (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    story += [tbl, space(), body(
        "Team: 2 senior engineers, 3 mid-level engineers, 1 project coordinator. The project lead "
        "has 4 years of AWS experience. Risk plan: weekly stand-ups and a shared project board in Notion."
    ), space()]

    story += [h2("4. Commercial Proposal"), body(
        "BrightPath Tech offers the most competitive pricing in this engagement:"
    )]
    cost_data = [
        ["Item", "Total (USD)"],
        ["Phase 1: Setup",              "$42,000"],
        ["Phase 2: Build",              "$118,000"],
        ["Phase 3: Testing & Launch",   "$35,000"],
        ["12-Month Basic Support",      "$28,000"],
        ["TOTAL",                       "$223,000"],
    ]
    cost_tbl = Table(cost_data, colWidths=[10*cm, 5*cm])
    cost_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#0066cc")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTSIZE",   (0,0), (-1,-1), 9),
        ("GRID",       (0,0), (-1,-1), 0.5, colors.grey),
        ("FONTNAME",   (0,-1), (-1,-1), "Helvetica-Bold"),
    ]))
    story += [cost_tbl, space(), body(
        "This pricing assumes scope does not change. Additional integrations are billed at $1,200/day. "
        "Travel is not included. Payment terms: 50% upfront, 50% on delivery."
    ), space()]

    story += [h2("5. Security and Compliance"), body(
        "We take security seriously and follow AWS security best practices including VPC isolation, "
        "IAM roles with least-privilege principles, and S3 bucket policies. Data is encrypted at rest "
        "using AWS KMS."
    ), body(
        "We do not currently hold ISO 27001 or SOC 2 certifications but are planning to pursue these "
        "in 2025. We can provide a self-assessment questionnaire on request. GDPR compliance is managed "
        "by our part-time legal advisor."
    ), body(
        "Audit logging is available via AWS CloudTrail. Penetration testing has not been formally "
        "conducted. We have not experienced any data breaches."
    ), space()]

    story += [h2("6. Support Model and Experience"), body(
        "We offer business-hours support (9am–5pm NZST, Mon–Fri) via email with a 4-hour response SLA. "
        "After-hours P1 support is available via an on-call roster at an additional $500/month."
    ), body(
        "Our completed projects include: Auckland Logistics Co. (Redshift migration, 2023, $85K) and "
        "SmallBank Ltd. (data reconciliation tool, 2022, $42K). We are a young company building our "
        "reference base and offer this engagement at a reduced rate to secure a marquee reference."
    )]
    doc.build(story)
    print(f"Created: {doc_path}")


# ─────────────────────────────────────────────────────────────────────────────
# Supplier 3: NexaWorks — balanced; strongest implementation plan + support model
# ─────────────────────────────────────────────────────────────────────────────
def build_nexaworks():
    doc_path = os.path.join(OUTPUT_DIR, "NexaWorks_RFP.pdf")
    doc = SimpleDocTemplate(doc_path, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    story = []
    story += [h1("REQUEST FOR PROPOSAL — ENTERPRISE DATA PLATFORM"), hr(),
              h1("PROPOSAL SUBMITTED BY: NEXAWORKS"), space()]

    story += [h2("1. Executive Summary"), body(
        "NexaWorks has been delivering enterprise technology solutions for 11 years, with a dedicated "
        "data engineering practice established in 2016. Our team of 35 full-time professionals has "
        "delivered 18 data platform projects across financial services, healthcare, and public sector. "
        "We bring a disciplined, methodology-driven approach that consistently delivers on time and "
        "within budget."
    ), body(
        "For this engagement we propose a hybrid lakehouse architecture on Azure, leveraging Azure "
        "Data Factory, Delta Lake on ADLS Gen2, and Azure Synapse Analytics. Our implementation "
        "approach is based on our NexaDeliver™ framework — a 6-phase methodology refined across all "
        "18 previous engagements. Total delivery timeline: 7.5 months. Total investment: $685,000."
    ), space()]

    story += [h2("2. Proposed Technical Solution"), body(
        "The NexaWorks solution centres on a medallion architecture (Bronze/Silver/Gold layers) "
        "implemented on Azure Data Lake Storage Gen2 with Delta Lake providing ACID transactions, "
        "schema enforcement, and time-travel capabilities. Azure Data Factory (ADF) orchestrates "
        "all ingestion pipelines with 247 pre-built connectors covering all 12 of the client's "
        "existing systems."
    ), body(
        "Azure Synapse Analytics provides unified analytics with dedicated SQL pools for heavy "
        "reporting and serverless pools for ad-hoc queries. Microsoft Purview handles data governance, "
        "lineage tracking, and the unified data catalogue. Power BI Premium is integrated for "
        "self-service analytics with row-level security."
    ), body(
        "Scalability: Delta Lake supports petabyte-scale data with automatic file compaction. "
        "Synapse auto-pauses during off-peak hours to minimise cost. We have demonstrated this "
        "architecture at 200 TB+ in production environments."
    ), space()]

    story += [h2("3. Implementation Plan"), body(
        "Our NexaDeliver™ framework ensures predictable delivery through six structured phases:"
    )]
    milestone_data = [
        ["Phase", "Weeks", "Deliverables", "Owner"],
        ["1. Inception",       "1–3",   "Stakeholder workshops, data inventory, arch decision records", "Lead Architect + BA"],
        ["2. Foundation",      "4–8",   "Azure environment, IaC templates, CI/CD pipelines, security baseline", "DevOps + Security"],
        ["3. Core Ingestion",  "9–16",  "All 12 source connectors, Bronze layer, data quality framework", "Data Engineering"],
        ["4. Analytics Layer", "17–22", "Silver & Gold layers, Synapse pools, Power BI reports", "Analytics team"],
        ["5. UAT & Hardening", "23–27", "Client UAT, performance tuning, disaster recovery test", "Full team + Client"],
        ["6. Go-Live",         "28–30", "Production cutover, hypercare support, knowledge transfer", "PM + All leads"],
    ]
    tbl = Table(milestone_data, colWidths=[3.5*cm, 1.5*cm, 8*cm, 4*cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1a5276")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTSIZE",   (0,0), (-1,-1), 8),
        ("GRID",       (0,0), (-1,-1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#eaf2f8")]),
    ]))
    story += [tbl, space(), body(
        "Risk Management: each phase has a formal risk register maintained in Jira. Key risks include "
        "legacy API stability (mitigated by mock-server testing before live integration), data quality "
        "issues (mitigated by automated DQ gates in Bronze layer), and stakeholder availability "
        "(mitigated by pre-agreed workshop schedule). Named delivery lead: Sarah Chen, PMP, 9 years exp."
    ), body(
        "Team: 1 Delivery Manager, 1 Lead Architect, 3 Data Engineers, 2 Analytics Engineers, "
        "1 DevOps Engineer, 1 Business Analyst, 1 Security Specialist, 1 QA Lead. All roles are "
        "confirmed and available for this engagement start date."
    ), space()]

    story += [h2("4. Commercial Proposal")]
    cost_data = [
        ["Phase / Item",                  "Effort (days)", "Rate (USD/day)", "Total (USD)"],
        ["1. Inception",                  "15",  "$1,800", "$27,000"],
        ["2. Foundation",                 "25",  "$1,800", "$45,000"],
        ["3. Core Ingestion",             "80",  "$1,800", "$144,000"],
        ["4. Analytics Layer",            "60",  "$1,800", "$108,000"],
        ["5. UAT & Hardening",            "30",  "$1,800", "$54,000"],
        ["6. Go-Live",                    "15",  "$1,800", "$27,000"],
        ["Azure Infrastructure (12 mths)", "—",  "—",      "$185,000"],
        ["NexaCare Pro Support (12 mths)", "—",  "—",      "$95,000"],
        ["TOTAL",                          "",   "",       "$685,000"],
    ]
    cost_tbl = Table(cost_data, colWidths=[6*cm, 3*cm, 3*cm, 3.5*cm])
    cost_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1a5276")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTSIZE",   (0,0), (-1,-1), 8),
        ("GRID",       (0,0), (-1,-1), 0.5, colors.grey),
        ("FONTNAME",   (0,-1), (-1,-1), "Helvetica-Bold"),
    ]))
    story += [cost_tbl, space(), body(
        "All rates are fixed. Infrastructure cost is estimated based on the client's stated data volumes; "
        "actual cost may vary ±10%. Payment: monthly in arrears against milestones. No upfront payment required."
    ), space()]

    story += [h2("5. Security and Compliance"), body(
        "NexaWorks holds ISO 27001:2022 (Cert #NW-ISO-2023-0088) and is currently undergoing SOC 2 "
        "Type II audit (expected completion Q3 2024). We are GDPR-compliant and can sign a DPA as "
        "part of the contract. All staff complete annual security awareness training."
    ), body(
        "Azure native security: Azure Defender for Cloud, Azure AD with Conditional Access MFA, "
        "Private Endpoints for all PaaS services, Azure Policy for governance guardrails. "
        "All data is encrypted in transit (TLS 1.3) and at rest (AES-256). Penetration test "
        "completed by CREST-certified firm in November 2023; all critical and high findings remediated."
    ), body(
        "Purview provides automated data classification, sensitivity labelling, and audit logs. "
        "Retention policies align with client's data governance framework."
    ), space()]

    story += [h2("6. Support Model and Experience"), body(
        "NexaCare Pro Support: 24/7 monitoring, P1 response < 30 minutes, dedicated Technical Account "
        "Manager, monthly service reviews, quarterly architecture reviews, and annual health checks. "
        "Support team is located in the same timezone (NZST/AEST)."
    ), body(
        "References (all available for calls):\n"
        "• NZ Ministry of Transport — enterprise data lakehouse, $820K, delivered on time, 2022\n"
        "• Pacific Health Group — clinical data platform, $1.1M, 2021, ongoing support\n"
        "• Kiwi Finance Ltd — real-time lending analytics, $560K, 2023\n"
        "• Wellington City Council — spatial data platform, $390K, 2023"
    )]
    doc.build(story)
    print(f"Created: {doc_path}")


# ─────────────────────────────────────────────────────────────────────────────
# Supplier 4: Orbit Digital — strong experience; vague integration; medium pricing
# ─────────────────────────────────────────────────────────────────────────────
def build_orbit():
    doc_path = os.path.join(OUTPUT_DIR, "Orbit_Digital_RFP.pdf")
    doc = SimpleDocTemplate(doc_path, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    story = []
    story += [h1("REQUEST FOR PROPOSAL — ENTERPRISE DATA PLATFORM"), hr(),
              h1("PROPOSAL SUBMITTED BY: ORBIT DIGITAL"), space()]

    story += [h2("1. Executive Summary"), body(
        "Orbit Digital is a boutique data consultancy with 16 years of continuous operation. "
        "Our 28-person team has delivered more than 30 enterprise data platforms across Australia, "
        "New Zealand, and South-East Asia. We are proud of our 100% reference rate — every client "
        "we have delivered for has agreed to act as a reference."
    ), body(
        "We propose a proven Google Cloud Platform solution based on BigQuery, Dataflow, and Looker, "
        "delivered in 8 months for $780,000. Our track record, depth of experience, and client "
        "relationships speak for themselves. We are confident this procurement will add a marquee "
        "name to both our portfolios."
    ), space()]

    story += [h2("2. Proposed Technical Solution"), body(
        "Our solution is built around Google BigQuery as the cloud data warehouse, Google Cloud "
        "Dataflow (Apache Beam) for stream and batch processing, and Pub/Sub for real-time event "
        "streaming. Looker provides the semantic layer and self-service analytics."
    ), body(
        "For integration, we plan to use Cloud Data Fusion and custom Cloud Functions to connect "
        "to the client's existing systems. The specific integration design will be finalised during "
        "Phase 1 discovery, as the details of each legacy system API were not fully described in "
        "the RFP documentation. We have extensive experience integrating with a wide variety of "
        "enterprise systems and are confident in our ability to deliver."
    ), body(
        "Scalability: BigQuery is inherently serverless and scales automatically. We have "
        "operated BigQuery environments at multi-terabyte scale with SLA compliance. Data quality "
        "is managed by dbt Cloud with automated testing on every pipeline run."
    ), space()]

    story += [h2("3. Implementation Plan"), body(
        "We propose delivery across four phases over 8 months:"
    )]
    milestone_data = [
        ["Phase", "Timeline", "Description"],
        ["Phase 1: Discovery",   "Months 1–2",  "Stakeholder interviews, system inventory, architecture design, security review"],
        ["Phase 2: Build",       "Months 3–5",  "Core BigQuery environment, Dataflow pipelines, integration connectors"],
        ["Phase 3: Analytics",   "Months 6–7",  "Looker dashboards, data quality, user acceptance testing"],
        ["Phase 4: Production",  "Month 8",     "Production cutover, training, support handover"],
    ]
    tbl = Table(milestone_data, colWidths=[3.5*cm, 3*cm, 11*cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1e3a5f")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTSIZE",   (0,0), (-1,-1), 8.5),
        ("GRID",       (0,0), (-1,-1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f0f4fa")]),
    ]))
    story += [tbl, space(), body(
        "Our delivery team for this engagement will include senior consultants from our established "
        "GCP practice. Specific names and CVs will be confirmed at contract stage. We allocate "
        "staff based on project needs and ensure the right skills are available at each phase. "
        "Risk management is handled through our standard project governance framework."
    ), space()]

    story += [h2("4. Commercial Proposal"), body(
        "Our pricing is as follows:"
    )]
    cost_data = [
        ["Item",                            "Total (USD)"],
        ["Phase 1: Discovery & Design",     "$95,000"],
        ["Phase 2: Core Build",             "$310,000"],
        ["Phase 3: Analytics Layer",        "$175,000"],
        ["Phase 4: Production & Training",  "$65,000"],
        ["12-Month Standard Support",       "$135,000"],
        ["TOTAL",                           "$780,000"],
    ]
    cost_tbl = Table(cost_data, colWidths=[10*cm, 5*cm])
    cost_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#1e3a5f")),
        ("TEXTCOLOR",  (0,0), (-1,0), colors.white),
        ("FONTSIZE",   (0,0), (-1,-1), 9),
        ("GRID",       (0,0), (-1,-1), 0.5, colors.grey),
        ("FONTNAME",   (0,-1), (-1,-1), "Helvetica-Bold"),
    ]))
    story += [cost_tbl, space(), body(
        "Pricing includes all professional services, travel within New Zealand, and 12 months of "
        "standard support. Infrastructure costs are billed monthly at actuals and are not included "
        "in the above. Estimated GCP infrastructure: $8,000–$14,000/month depending on usage."
    ), space()]

    story += [h2("5. Security and Compliance"), body(
        "Orbit Digital holds ISO 27001:2013 certification and is in the process of upgrading to "
        "the 2022 standard. SOC 2 Type I has been completed; Type II is planned for 2024. "
        "Our GDPR and NZ Privacy Act 2020 compliance frameworks are mature and have been "
        "reviewed by external counsel."
    ), body(
        "GCP security: all data is encrypted using Google-managed keys (CMEK available on request). "
        "IAM is governed by principle of least privilege. VPC Service Controls are used to "
        "restrict data egress. Security Command Center is enabled for continuous threat detection."
    ), body(
        "Annual third-party security assessments are conducted. The most recent assessment (June 2023) "
        "identified two medium-severity findings, both remediated within 30 days. No critical findings."
    ), space()]

    story += [h2("6. Support Model and Experience"), body(
        "Orbit Digital's support team provides 24/7 monitoring with a P1 SLA of 1 hour and "
        "standard support hours of 7am–7pm NZST. We assign a dedicated Technical Lead for the "
        "first 6 months post go-live to ensure continuity."
    ), body(
        "Our experience is unmatched in this region. Selected references:"
    ), body(
        "• ANZ Banking Group — enterprise data warehouse migration to BigQuery, $2.1M, 2021–2022\n"
        "• Telecom NZ — customer analytics platform, $1.4M, 2020–2021, ongoing optimisation\n"
        "• Southern Cross Health Insurance — claims analytics, $680K, 2022\n"
        "• NZ Police — operational data platform, $950K, 2023\n"
        "• Fonterra — supply chain analytics, $1.1M, ongoing since 2019\n"
        "Contact details for all references provided in Appendix B."
    )]
    doc.build(story)
    print(f"Created: {doc_path}")


if __name__ == "__main__":
    build_apex()
    build_brightpath()
    build_nexaworks()
    build_orbit()
    print("\nAll 4 supplier PDFs created in the 'pdfs/' directory.")
