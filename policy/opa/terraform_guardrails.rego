package main

import rego.v1

required_tags := {"owner", "cost_center", "env", "app"}

allowed_regions := {
	"ap-southeast-1",
	"us-east-1",
	"eu-west-1",
	"southeastasia",
	"eastus",
	"westeurope",
	"asia-southeast1",
	"us-central1",
	"europe-west1",
}

taggable_aws_azure_types := {
	"aws_vpc",
	"aws_subnet",
	"aws_s3_bucket",
	"aws_db_instance",
	"aws_eks_cluster",
	"aws_kms_key",
	"aws_secretsmanager_secret",
	"aws_ebs_volume",
	"aws_iam_role",
	"aws_cloudwatch_log_group",
	"aws_nat_gateway",
	"aws_security_group",
	"azurerm_resource_group",
	"azurerm_virtual_network",
	"azurerm_kubernetes_cluster",
	"azurerm_storage_account",
	"azurerm_postgresql_flexible_server",
	"azurerm_key_vault",
	"azurerm_log_analytics_workspace",
}

taggable_gcp_label_types := {
	"google_storage_bucket",
	"google_container_cluster",
	"google_bigquery_dataset",
	"google_secret_manager_secret",
	"google_kms_crypto_key",
}

mutating_change(rc) if {
	some action in rc.change.actions
	action in {"create", "update"}
}

extracted_tags(rc) := tags if {
	rc.type in taggable_aws_azure_types
	after_tags := object.get(rc.change.after, "tags", {})
	after_tags_all := object.get(rc.change.after, "tags_all", {})
	raw := object.union(after_tags_all, after_tags)
	tags := {k: v | some k, v in raw; is_string(v); trim_space(v) != ""}
}

extracted_tags(rc) := labels if {
	rc.type in taggable_gcp_label_types
	raw := object.get(rc.change.after, "labels", {})
	labels := {k: v | some k, v in raw; is_string(v); trim_space(v) != ""}
}

extracted_tags(rc) := labels if {
	rc.type == "google_sql_database_instance"
	some s in object.get(rc.change.after, "settings", [])
	raw := object.get(s, "user_labels", {})
	labels := {k: v | some k, v in raw; is_string(v); trim_space(v) != ""}
}

# 1. Required tags (owner, cost_center, env, app)
deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	tags := extracted_tags(rc)
	missing := {tag | some tag in required_tags; not tags[tag]}
	count(missing) > 0
	msg := sprintf("%s (%s) is missing mandatory tags: %v", [rc.address, rc.type, missing])
}

# 2. Allowed regions on resource attributes
deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	loc := object.get(rc.change.after, "location", "")
	is_string(loc)
	loc != ""
	not loc in allowed_regions
	msg := sprintf("%s (%s) uses disallowed region/location %q", [rc.address, rc.type, loc])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	reg := object.get(rc.change.after, "region", "")
	is_string(reg)
	reg != ""
	not reg in allowed_regions
	msg := sprintf("%s (%s) uses disallowed region %q", [rc.address, rc.type, reg])
}

# Allowed region check on Terraform root input variable when present
deny contains msg if {
	var_region := input.variables.region.value
	is_string(var_region)
	var_region != ""
	not var_region in allowed_regions
	msg := sprintf("Input variable region %q is outside approved multi-cloud allowlist", [var_region])
}

# 3. Encryption at rest
deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "aws_db_instance"
	object.get(rc.change.after, "storage_encrypted", false) != true
	msg := sprintf("%s must enable storage_encrypted = true", [rc.address])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "aws_ebs_volume"
	object.get(rc.change.after, "encrypted", false) != true
	msg := sprintf("%s must enable encrypted = true", [rc.address])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "aws_s3_bucket_server_side_encryption_configuration"
	some r in object.get(rc.change.after, "rule", [])
	some d in object.get(r, "apply_server_side_encryption_by_default", [])
	sse := object.get(d, "sse_algorithm", "")
	not sse in {"aws:kms", "aws:kms:dsse"}
	msg := sprintf("%s must enforce KMS encryption (aws:kms), got %q", [rc.address, sse])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "aws_kms_key"
	object.get(rc.change.after, "enable_key_rotation", false) != true
	msg := sprintf("%s must set enable_key_rotation = true", [rc.address])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "azurerm_storage_account"
	object.get(rc.change.after, "min_tls_version", "") != "TLS1_2"
	msg := sprintf("%s must enforce min_tls_version = \"TLS1_2\"", [rc.address])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "google_storage_bucket"
	enc := object.get(rc.change.after, "encryption", [])
	count(enc) == 0
	msg := sprintf("%s must configure CMEK encryption block with default_kms_key_name", [rc.address])
}

# 4. No public storage or public databases
deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "aws_s3_bucket_public_access_block"
	after := rc.change.after
	not all_s3_public_blocks_enabled(after)
	msg := sprintf("%s must set all four S3 public access block flags to true", [rc.address])
}

all_s3_public_blocks_enabled(after) if {
	object.get(after, "block_public_acls", false) == true
	object.get(after, "block_public_policy", false) == true
	object.get(after, "ignore_public_acls", false) == true
	object.get(after, "restrict_public_buckets", false) == true
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "aws_s3_bucket_acl"
	acl := object.get(rc.change.after, "acl", "")
	acl in {"public-read", "public-read-write", "authenticated-read"}
	msg := sprintf("%s sets prohibited public ACL %q", [rc.address, acl])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "aws_db_instance"
	object.get(rc.change.after, "publicly_accessible", false) == true
	msg := sprintf("%s must not set publicly_accessible = true", [rc.address])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "azurerm_storage_account"
	object.get(rc.change.after, "allow_nested_items_to_be_public", true) == true
	msg := sprintf("%s must set allow_nested_items_to_be_public = false", [rc.address])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "azurerm_storage_account"
	object.get(rc.change.after, "public_network_access_enabled", true) == true
	msg := sprintf("%s must set public_network_access_enabled = false", [rc.address])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "azurerm_postgresql_flexible_server"
	object.get(rc.change.after, "public_network_access_enabled", true) == true
	msg := sprintf("%s must disable public_network_access_enabled", [rc.address])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "google_storage_bucket"
	object.get(rc.change.after, "public_access_prevention", "") != "enforced"
	msg := sprintf("%s must enforce public_access_prevention = \"enforced\"", [rc.address])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type in {"google_storage_bucket_iam_member", "google_storage_bucket_iam_binding"}
	member := object.get(rc.change.after, "member", "")
	member in {"allUsers", "allAuthenticatedUsers"}
	msg := sprintf("%s must not grant storage IAM access to %q", [rc.address, member])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "google_storage_bucket_iam_binding"
	some member in object.get(rc.change.after, "members", [])
	member in {"allUsers", "allAuthenticatedUsers"}
	msg := sprintf("%s must not grant storage IAM access to %q", [rc.address, member])
}

deny contains msg if {
	some rc in input.resource_changes
	mutating_change(rc)
	rc.type == "google_sql_database_instance"
	some s in object.get(rc.change.after, "settings", [])
	some ip in object.get(s, "ip_configuration", [])
	object.get(ip, "ipv4_enabled", false) == true
	msg := sprintf("%s must disable public IPv4 access (ipv4_enabled = false)", [rc.address])
}
