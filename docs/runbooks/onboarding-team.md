# Runbook: Onboarding a New Application Team

## Scope
Registers a new product team into `cloud-control-plane` so they can provision self-service databases, object buckets, and clusters across AWS, Azure, and GCP with accurate cost attribution and compliance guardrails.

## Prerequisites
- Approved `cost_center` identifier from Finance/FinOps (format: `cc-<4-digits>`, e.g., `cc-4210`).
- Designated team slug (`owner`, lowercase kebab-case, e.g., `payments-core`).
- Target cloud(s) and allowed region(s) confirmed against `policy/opa/terraform_guardrails.rego`.

## Procedure

### 1. Register Team Ownership in Backstage Catalog
Create or update the team's `Group` entity in `backstage/catalog-info.yaml` (or the team's Git repository discovered by Backstage):
```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-core
spec:
  type: team
  profile:
    displayName: Payments Core Engineering
  children: []
```

### 2. Provision Team Namespace and Crossplane RBAC
Ensure the management cluster namespace enforces Kyverno required labels (`owner`, `cost_center`, `env`, `app`):
```bash
kubectl create namespace team-payments-core --dry-run=client -o yaml | kubectl apply -f -
kubectl label namespace team-payments-core \
  owner=payments-core \
  cost_center=cc-4210 \
  env=dev \
  app=platform-onboarding --overwrite
```

### 3. Configure Workload Identity / Service Account Access
- **AWS:** Create a scoped IAM role with EKS Pod Identity binding to namespace `team-payments-core`.
- **Azure:** Add federated identity credential in Entra ID bound to `system:serviceaccount:team-payments-core:default`.
- **GCP:** Bind `roles/iam.workloadIdentityUser` on the team GCP service account to `team-payments-core/default`.

### 4. Verify First Self-Service Claim
1. Open Backstage **Create -> Request Cloud Resource (`XDatabase` / `XBucket` / `XCluster`)**.
2. Submit a pull request with `owner: payments-core` and `cost_center: cc-4210`.
3. Confirm OPA/Conftest and Kyverno checks pass in CI and verify the new resource appears in `GET /api/v1/resources?owner=payments-core` and Backstage Cost Card within one sync cycle.
