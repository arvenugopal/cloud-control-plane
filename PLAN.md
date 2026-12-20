# Build Plan — `cloud-control-plane`

## 1. Repository Tree

```text
cloud-control-plane/
├── PLAN.md
├── README.md                              # Opens with Product Statement, Description, Objective, Quick Start, Architecture summary
├── LICENSE                                # Apache 2.0
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── .gitignore
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   └── good-first-issue.md
│   └── workflows/
│       └── ci.yml                         # ruff, mypy, pytest, bandit, pip-audit, opa/conftest, terraform validate/tflint/checkov, compose/demo check
├── docs/
│   ├── ARCHITECTURE.md                    # Product Statement, C4 Context, C4 Container, AWS/Azure/GCP Deployment Diagrams
│   ├── adr/
│   │   ├── ADR-001-crossplane-vs-terraform.md
│   │   ├── ADR-002-focus-cost-schema.md
│   │   └── ADR-003-plan-hash-approval.md
│   ├── runbooks/
│   │   ├── onboarding-team.md
│   │   ├── rotating-keys.md
│   │   └── handling-drift.md
│   └── good-first-issues.md               # 10 concrete issues labelled good first issue (created on GitHub at release)
├── modules/
│   ├── common/                            # Shared variables contract, naming conventions, mandatory tagging (owner, cost_center, env, app)
│   ├── aws/                               # Landing zone: hub-spoke VPC, private EKS, IAM OIDC, KMS, CloudWatch/CloudTrail, Secrets Manager, S3 CUR+Athena, RDS/S3 state notes
│   ├── azure/                             # Landing zone: hub-spoke VNet, private AKS, Entra Workload Identity, Key Vault, Log Analytics, Cost Export Storage
│   └── gcp/                               # Landing zone: hub-spoke VPC, private GKE, Workload Identity, KMS, Cloud Logging, Secret Manager, BigQuery Billing Export
├── envs/
│   ├── aws/{dev,stage,prod}/              # Environment compositions pinning common contract per AWS env
│   ├── azure/{dev,stage,prod}/            # Environment compositions pinning common contract per Azure env
│   └── gcp/{dev,stage,prod}/              # Environment compositions pinning common contract per GCP env
├── crossplane/
│   ├── providers/                         # AWS, Azure, GCP provider manifests & ProviderConfigs
│   ├── xrds/                              # XDatabase, XBucket, XCluster CustomResourceDefinitions
│   └── compositions/                      # Multi-cloud compositions mapping XDatabase -> RDS/AzurePG/CloudSQL, XBucket -> S3/Blob/GCS, XCluster -> EKS/AKS/GKE
├── policy/
│   ├── opa/                               # Rego policies for conftest on Terraform plans (tags, regions, encryption, public storage) + opa unit tests
│   └── kyverno/                           # ClusterPolicy manifests (no privileged pods, required labels, encrypted PVCs) + kyverno test fixtures
├── services/
│   ├── shared/                            # OIDC JWT validator, FOCUS schema SQLAlchemy models, Postgres repo, OpenTelemetry init, HTML/JSON compliance report generator
│   ├── inventory/                         # FastAPI Inventory API + MCP server + Terraform drift checker job
│   └── finops/                            # FastAPI FinOps API + AWS CUR 2.0 / Azure Cost / GCP BigQuery ingesters, waste finder, forecast, budget alerts
├── pipelines/
│   ├── common/                            # Shared plan-hash verification helper script
│   ├── aws/                               # CodeConnections + CodePipeline V2 Terraform, buildspec-{validate,plan,apply,verify,services}.yml
│   ├── azure/                             # azure-pipelines-{infra,services}.yml, pipelines/azure/templates/, Terraform azuredevops provider
│   └── gcp/                               # cloudbuild-{validate,plan,apply,services}.yaml, clouddeploy.yaml, skaffold.yaml, Terraform triggers & Cloud Deploy
├── backstage/
│   ├── catalog-info.yaml                  # System cloud-control-plane, Components (finops, inventory), Resources, REST & MCP API entities
│   ├── templates/                         # Scaffolder templates: request-resource (XDatabase/XBucket/XCluster PR), add-environment
│   └── mkdocs.yml                         # TechDocs configuration indexing docs/ARCHITECTURE.md, ADRs, and runbooks
├── demo/
│   ├── docker-compose.yml                 # Local demo: Postgres + LocalStack (AWS) + Azurite (Azure) + GCP Emulator + Inventory/MCP + FinOps
│   ├── kind-config.yaml                   # Local kind Kubernetes cluster config for Crossplane & Kyverno verification
│   ├── sample_data/                       # Sample AWS CUR 2.0 CSV/JSON, Azure Cost export, GCP billing JSON, and Terraform plan fixtures
│   └── run_demo.sh                        # End-to-end offline demo (load inventory, ingest FOCUS bills, run OPA compliance report, run drift check)
└── tests/
    ├── conftest.py                        # Ephemeral RS256 JWKS test issuer & isolated SQLite/Postgres harness
    ├── unit/                              # Service unit tests, FOCUS normalization, MCP server, drift checker, OPA/Kyverno policy tests
    ├── integration/                       # End-to-end FastAPI OIDC + MCP + Compliance Report + Sample Data pipeline tests
    └── terraform/                         # Native `terraform test` files (`.tftest.hcl`) & module validation
```

---

## 2. Milestone Build Plan

Each milestone concludes with full test execution and result reporting before advancing.

| Milestone | Scope | Verification Gate |
| :--- | :--- | :--- |
| **M1: Governance, ADRs, Runbooks & Policy Rules** | Root metadata (Apache 2.0 `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, 10 good-first-issue templates), 3 ADRs, 3 Runbooks, OPA Rego policies (`policy/opa/`), Kyverno policies (`policy/kyverno/`). | OPA policy tests (unit/fixture checks via Python/OPA), Kyverno schema/rule assertions, YAML linting. |
| **M2: Shared Variables Contract & Multi-Cloud Terraform Landing Zones** | `modules/common/` (contract, naming, tagging), `modules/aws/`, `modules/azure/`, `modules/gcp/`, and `envs/{aws,azure,gcp}/{dev,stage,prod}/`. | `terraform fmt -check`, `terraform validate`, `tflint`, `checkov`, `conftest` / OPA policy verification, `.tftest.hcl` module tests. |
| **M3: Crossplane XRDs & Multi-Cloud Compositions** | `crossplane/` providers, XRDs (`XDatabase`, `XBucket`, `XCluster`), and 3-cloud compositions (`AWS`, `Azure`, `GCP`). | YAML schema & Crossplane composition structural validation tests (`pytest`). |
| **M4: Backend Services — Inventory + MCP, FinOps FOCUS & Drift Checker** | `services/shared/` (OIDC RS256 JWKS auth, OTel, Postgres models, compliance JSON/HTML generator), `services/inventory/` (FastAPI + MCP tools + drift checker), `services/finops/` (CUR 2.0 / Azure Cost / GCP BigQuery -> FOCUS schema, idle waste finder, forecast, budget alerts). | `pytest` unit + integration tests, `ruff`, `mypy`, `bandit`, `pip-audit`. |
| **M5: Native CI/CD Pipelines (AWS, Azure, GCP) & Backstage Integration** | `pipelines/common/` plan-hash script, `pipelines/aws/` (CodeConnections, CodePipeline V2 Terraform, `buildspec-*.yml`), `pipelines/azure/` (multi-stage YAML + templates + `azuredevops` TF), `pipelines/gcp/` (Cloud Build triggers + `clouddeploy.yaml` + `skaffold.yaml` + TF), `backstage/` (catalog entities, REST/MCP APIs, Cost/Compliance/Drift plugin specs, 2 Scaffolder templates, TechDocs). | Terraform validate + Checkov on pipeline modules, Backstage YAML/catalog schema tests, plan-hash script tests. |
| **M6: Local Demo Stack, README, GitHub Publishing & 10 Good First Issues** | `demo/` (`docker-compose.yml`, `kind-config.yaml`, sample AWS/Azure/GCP cost & plan fixtures, `run_demo.sh`), GitHub Actions CI, complete `README.md`, push as `Venugopal A.R.`, create 10 labelled `good first issue` issues on GitHub, verify green CI. | Full `pytest`, `ruff`, `mypy`, `bandit`, `pip-audit`, offline demo execution, and green GitHub Actions across all checks. |
