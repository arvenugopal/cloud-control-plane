# Runbook: Rotating Keys, Secrets, and Federation Credentials

## Scope
Covers scheduled and emergency rotation of KMS customer-managed keys, cloud secret stores synced via External Secrets Operator (ESO), Workload Identity / OIDC trust configurations, and API OIDC signing keys. Zero long-lived static cloud credentials are permitted anywhere in the platform.

## 1. KMS Encryption Keys (Non-Destructive Annual / On-Demand Rotation)
- **AWS KMS (`modules/aws`):** Automatic annual key rotation is enabled via `enable_key_rotation = true`. To trigger an immediate manual key rotation without breaking existing ciphertext:
  ```bash
  aws kms rotate-key-on-demand --key-id alias/ccp-<env>-cmk --region ap-southeast-1
  ```
- **Azure Key Vault (`modules/azure`):** Rotate the CMK version in Key Vault (never purge active wrapping keys) and verify `azurerm_postgresql_flexible_server` picks up the new version automatically via key auto-rotation policy.
- **GCP Cloud KMS (`modules/gcp`):** Trigger a new primary `CryptoKeyVersion` with `gcloud kms keys versions create --key=ccp-<env>-cmk --keyring=ccp-<env>-ring --location=asia-southeast1 --primary`.

## 2. Database & Service Secrets (External Secrets Operator)
1. Generate a new secret version inside the native store:
   - AWS: `aws secretsmanager rotate-secret --secret-id ccp/<env>/finops-db`
   - Azure: `az keyvault secret set --vault-name kv-ccp-<env> --name finops-db-dsn --value ...`
   - GCP: `gcloud secrets versions add ccp-<env>-finops-db --data-file=-`
2. Force ESO to re-reconcile Kubernetes `Secret` objects ahead of its default `refreshInterval`:
   ```bash
   kubectl annotate externalsecret -A force-sync="$(date +%s)" --overwrite
   ```
3. Verify pods pick up updated mounted secrets or execute a zero-downtime rollout restart:
   ```bash
   kubectl rollout restart deployment/inventory-api deployment/finops-api -n cloud-control-plane
   ```

## 3. CI/CD & OIDC Signing Keys (JWKS)
- **GitHub / Cloud CI Identities:** Verify OIDC trust subjects (`sub` claims) match the repository/branch pattern (`repo:arvenugopal/cloud-control-plane:ref:refs/heads/main`). Remove deprecated thumbprints or unused federated credentials immediately after rotation.
- **API OIDC JWKS:** Wait for the JWKS cache TTL in `services/shared/auth.py` (default 300s) before retiring the previous public key `kid` from your IdP metadata endpoint so zero valid in-flight tokens fail verification.
