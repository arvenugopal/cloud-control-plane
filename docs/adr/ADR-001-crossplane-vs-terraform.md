# ADR-001: Crossplane vs Terraform-Only Provisioning

- **Status:** Accepted
- **Date:** 2026-12-20
- **Decision Makers:** Platform & Cloud Architecture

## Context

The control plane manages two distinct infrastructure lifecycles across AWS, Azure, and GCP:
1. Foundational landing zones (hub-and-spoke networks, IAM/Workload Identity federation, KMS keys, central log sinks, Kubernetes management clusters, Terraform remote state).
2. Application-level self-service resources ordered by product teams (`XDatabase`, `XBucket`, `XCluster`).

Using only Terraform for self-service forces application teams either to copy/paste HCL modules and wait for central platform PR reviews, or to maintain brittle ticket-driven Terraform workspaces without continuous configuration drift self-healing. Conversely, using Crossplane to bootstrap the initial cloud network, KMS roots of trust, and Kubernetes cluster creates a circular dependency ("who provisions the management cluster running Crossplane?").

## Decision

Adopt a strict split boundary:
- **Terraform** provisions and governs all foundational landing zone layers (`modules/{common,aws,azure,gcp}`, `envs/`), CI/CD pipelines (`pipelines/`), and the management Kubernetes clusters (EKS, AKS, GKE).
- **Crossplane** runs inside the management Kubernetes clusters and exposes opinionated Composite Resource Definitions (`XDatabase`, `XBucket`, `XCluster`) backed by AWS, Azure, and GCP compositions. Application teams order infrastructure using portable YAML claims via Backstage Scaffolder pull requests.

## Consequences

- **Positive:** Teams get cloud-agnostic self-service APIs (`XDatabase` compiles cleanly to RDS PostgreSQL, Azure Database for PostgreSQL, or Cloud SQL) with continuous Kubernetes reconciliation against out-of-band drift.
- **Positive:** Foundational network, KMS, and IAM boundaries remain immutable outside application pull requests and gated behind plan-hash CI/CD approvals.
- **Trade-off:** Platform engineers must maintain both Terraform modules and Crossplane compositions, and run management clusters reliably with Workload Identity / Pod Identity bindings.
