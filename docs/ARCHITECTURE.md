# Architecture — `cloud-control-plane`

## Product Statement

- **What it is:** One control plane for a company that runs on AWS, Azure and GCP at the same time.
- **Problem it solves:** Each cloud is set up differently, costs are spread across three bills, rules like tagging and encryption are enforced unevenly, and teams wait days for a database or cluster.
- **Who uses it:** Platform and cloud teams (build and govern), application teams (self-service), finance and FinOps (cost), security and audit (compliance).
- **What it does:**
  - Creates secure, standard landing zones on all three clouds from one set of inputs.
  - Lets teams order databases, storage and clusters in minutes, the same way on every cloud.
  - Shows all cloud cost in one view per team and service, finds waste and forecasts the month.
  - Enforces the same security and tagging rules everywhere and reports who is compliant.
  - Keeps one live inventory of everything running and alerts when it drifts from the code.
  - Gives other tools (the developer portal, AI agents) an API to ask "what runs where, what does it cost, is it compliant".
- **Outcomes measured:** Time to provision (days to minutes), percent of resources compliant, cloud cost saved per month, drift incidents found.
- **Out of scope:** Application code, end-user apps, billing or invoicing.

---

## 1. C4 Context Diagram

```mermaid
flowchart TB
    PTEAM["Platform & Cloud Teams\n(Build & govern landing zones)"]
    ATEAM["Application Teams\n(Self-service infra & catalog)"]
    FINOPS["Finance & FinOps\n(Multi-cloud FOCUS cost & budgets)"]
    SEC["Security & Audit\n(Compliance, guardrails, drift)"]

    CCP["Cloud Control Plane\n(Landing zones, Crossplane, FinOps,\nInventory + MCP, Policy Guardrails)"]

    PORTAL["Developer Portal (Backstage)\n(Catalog, Scaffolder, Cost/Compliance Cards)"]
    AGENTS["Agent Platform & External Tools\n(Query inventory, cost, compliance via REST/MCP)"]

    AWS["Amazon Web Services\n(CodeConnections, CodePipeline, EKS, RDS, S3, CUR 2.0)"]
    AZ["Microsoft Azure\n(Azure Pipelines, AKS, PG Flexible, Blob, Cost Export)"]
    GCP["Google Cloud Platform\n(Cloud Build, Cloud Deploy, GKE, Cloud SQL, GCS, BigQuery)"]

    PTEAM -->|Configures modules, XRDs, policies| CCP
    ATEAM -->|Requests XDatabase / XBucket / XCluster via PR| PORTAL
    FINOPS -->|Reviews FOCUS bills, waste, forecasts| CCP
    SEC -->|Audits OPA/Kyverno reports & drift alerts| CCP

    PORTAL -->|Scaffolder PRs & plugin reads| CCP
    AGENTS -->|OIDC REST & MCP tool calls| CCP

    CCP -->|Native CI/CD + Terraform + Crossplane| AWS
    CCP -->|Native CI/CD + Terraform + Crossplane| AZ
    CCP -->|Native CI/CD + Terraform + Crossplane| GCP
```

---

## 2. C4 Container Diagram

```mermaid
flowchart LR
    subgraph Users["Consumers & Portals"]
        BS["Backstage Portal & TechDocs"]
        AGENT["AI Agents (Service Accounts / OIDC)"]
        CLI["Platform CLI / Native Pipelines"]
    end

    subgraph ControlPlane["Cloud Control Plane Services (Management K8s Cluster)"]
        INV["Inventory API + MCP Server\n(FastAPI, OIDC JWT, OTel)"]
        FIN["FinOps API & Ingest Jobs\n(FastAPI, FOCUS Normalizer, Forecast)"]
        DRIFT["Drift Checker Job\n(Scheduled terraform plan & diff)"]
        POL["Policy Evaluator\n(OPA/conftest + Kyverno Report Engine)"]
        XP["Crossplane + Providers\n(AWS / Azure / GCP Compositions)"]
        PG[("PostgreSQL\n(Inventory, Drift, FOCUS Cost Tables)")]
        OBJ[("Object Storage\n(HTML/JSON Compliance & Digest Reports)")]
        INV --> PG
        FIN --> PG
        DRIFT --> INV
        POL --> OBJ
    end

    IDP["Enterprise OIDC Issuer\n(Cognito / Entra ID / Cloud Identity / Local OIDC)"]

    BS -->|REST + Entity Sync| INV
    BS -->|Cost Card API| FIN
    AGENT -->|MCP & REST + Bearer JWT| INV
    CLI -->|Plan-Hash Verified Apply| POL
    INV -.->|JWKS Verification| IDP
    FIN -.->|JWKS Verification| IDP
    XP -->|Provisions XRDs| ControlPlane
```

---

## 3. Native Per-Cloud Deployment Diagrams

### 3a. AWS Deployment Architecture

```mermaid
flowchart TB
    GH["GitHub Repo"] -->|CodeConnections| CP["AWS CodePipeline V2"]
    subgraph AWSStages["Native AWS CI/CD"]
        CBV["CodeBuild: Validate\n(fmt, tflint, checkov, conftest)"]
        CBP["CodeBuild: Plan\n(Save plan + SHA-256 to S3)"]
        APP["Manual Approval\n(Verify Plan Hash)"]
        CBA["CodeBuild: Apply / Service Deploy\n(Trivy, cosign, Helm to EKS)"]
        CBK["CodeBuild: Verify\n(Smoke test + Drift check)"]
        CP --> CBV --> CBP --> APP --> CBA --> CBK
    end

    subgraph AWSMgmt["AWS Landing Zone & Management Plane"]
        EKS["Private EKS Cluster\n(Crossplane, Inventory, FinOps, Kyverno)"]
        ECR["Amazon ECR\n(Signed Images + SBOM)"]
        RDS["RDS PostgreSQL\n(KMS Encrypted)"]
        CUR["S3 CUR 2.0 + Athena\n(Ingested by FinOps)"]
        S3S["S3 Terraform State\n(+ Lock / Versioning)"]
        SM["AWS Secrets Manager\n+ KMS CMK + CloudWatch"]
    end

    CBV -.->|IAM Role per Stage| S3S
    CBA --> ECR
    CBA --> EKS
    EKS --> RDS
    EKS --> CUR
    EKS --> SM
```

### 3b. Azure Deployment Architecture

```mermaid
flowchart TB
    REPO["GitHub / Azure Repos"] --> AZP["Azure Pipelines Multi-Stage YAML"]
    subgraph AzureStages["Native Azure CI/CD (Workload Identity Federation)"]
        V["Stage: Validate\n(fmt, tflint, checkov, conftest)"]
        P["Stage: Plan\n(Publish plan + SHA-256 Artifact)"]
        E["Environments: dev -> stage -> prod\n(Approval Checks on stage & prod)"]
        A["Stage: Apply / Helm to AKS\n(Verify Plan Hash, Trivy, cosign)"]
        V --> P --> E --> A
    end

    subgraph AzureMgmt["Azure Landing Zone & Management Plane"]
        AKS["Private AKS Cluster\n(Crossplane, Inventory, FinOps, Kyverno)"]
        ACR["Azure Container Registry\n(Signed Images + SBOM)"]
        AZPG["Azure Database for PostgreSQL\n(CMK Encrypted)"]
        COST["Storage Cost Exports\n(Ingested by FinOps)"]
        BLOB["Azure Storage Blob\n(Lease Lock State)"]
        KV["Azure Key Vault + Log Analytics\n+ Entra Workload Identity"]
    end

    AZP -.->|Federated OIDC Service Connection| BLOB
    A --> ACR
    A --> AKS
    AKS --> AZPG
    AKS --> COST
    AKS --> KV
```

### 3c. GCP Deployment Architecture

```mermaid
flowchart TB
    GH2["GitHub (2nd Gen Cloud Build Repo)"] --> CBT["Cloud Build Triggers\n(Dedicated SA + Workload Identity)"]
    subgraph GCPStages["Native GCP CI/CD"]
        CB1["cloudbuild-validate.yaml\n(fmt, tflint, checkov, conftest)"]
        CB2["cloudbuild-plan.yaml\n(GCS plan + SHA-256)"]
        CB3["cloudbuild-apply.yaml\n(Trigger Approval + Hash Check)"]
        CD["Cloud Deploy + Skaffold\n(dev -> stage -> prod; requireApproval on prod)"]
        CB1 --> CB2 --> CB3
        CB1 --> CD
    end

    subgraph GCPMgmt["GCP Landing Zone & Management Plane"]
        GKE["Private GKE Cluster\n(Crossplane, Inventory, FinOps, Kyverno)"]
        AR["Artifact Registry\n(Signed Images + SBOM)"]
        CSQL["Cloud SQL PostgreSQL\n(CMEK Encrypted)"]
        BQ["BigQuery Billing Export\n(Ingested by FinOps)"]
        GCS["GCS Bucket State\n(Object Versioning)"]
        SMG["Secret Manager + Cloud KMS\n+ Cloud Logging"]
    end

    CBT -.->|Workload Identity| GCS
    CD --> AR
    CD --> GKE
    GKE --> CSQL
    GKE --> BQ
    GKE --> SMG
```

---

## 4. Plan-Hash Integrity Guarantee

Across **CodePipeline V2**, **Azure Pipelines**, and **Cloud Build / Cloud Deploy**, infrastructure changes enforce an identical three-step invariant:

1. **Plan Stage:** Generates the binary Terraform plan (`tfplan.bin`) and writes its SHA-256 digest (`tfplan.sha256`) alongside human-readable summary output.
2. **Approval Gate:** Approvers inspect the plan summary and digest (`Plan SHA-256`) before granting approval.
3. **Apply Stage:** Recomputes `sha256sum tfplan.bin` inside the apply step and aborts non-zero if it does not match the digest recorded before approval (CodePipeline variable, Azure job output variable, or the approved Cloud Build substitution), never the digest file stored beside the plan. What was approved is then bit-for-bit what is applied.

---

## 5. Security, Traceability & Cost Model

- **Unified Variables Contract (`modules/common/`):** All three cloud landing zones take the same inputs (`region`, `cidr`, `cluster_size`, `env`, `owner`, `cost_center`) and stamp mandatory tags (`owner`, `cost_center`, `env`, `app`).
- **Identity & Secrets:** OIDC JWT verification (via JWKS) on all FastAPI endpoints, dedicated service accounts for external agents/Backstage, Workload Identity / IRSA for Kubernetes workloads, External Secrets Operator backed by Secrets Manager / Key Vault / Secret Manager. Zero long-lived cloud keys.
- **Supply Chain & Runtime Security:** Conftest/OPA on Terraform plans, Kyverno policies on clusters (`require-labels`, `disallow-privileged`, `encrypted-storage`), Trivy image scan, cosign image signing & SBOM attestations.
- **Observability:** OpenTelemetry traces emitted by `inventory` and `finops` services; structured logs routed cleanly to CloudWatch, Azure Monitor/Log Analytics, and Cloud Logging.
