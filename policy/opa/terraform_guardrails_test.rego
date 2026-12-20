package main_test

import rego.v1

import data.main

base_tags := {
	"owner": "platform-core",
	"cost_center": "cc-1001",
	"env": "prod",
	"app": "cloud-control-plane",
}

test_compliant_plan_passes if {
	plan := {
		"variables": {"region": {"value": "ap-southeast-1"}},
		"resource_changes": [
			{
				"address": "module.aws.aws_db_instance.finops",
				"type": "aws_db_instance",
				"change": {
					"actions": ["create"],
					"after": {
						"region": "ap-southeast-1",
						"storage_encrypted": true,
						"publicly_accessible": false,
						"tags": base_tags,
					},
				},
			},
			{
				"address": "module.azure.azurerm_storage_account.reports",
				"type": "azurerm_storage_account",
				"change": {
					"actions": ["create"],
					"after": {
						"location": "southeastasia",
						"min_tls_version": "TLS1_2",
						"allow_nested_items_to_be_public": false,
						"public_network_access_enabled": false,
						"tags": base_tags,
					},
				},
			},
			{
				"address": "module.gcp.google_storage_bucket.state",
				"type": "google_storage_bucket",
				"change": {
					"actions": ["create"],
					"after": {
						"location": "asia-southeast1",
						"public_access_prevention": "enforced",
						"encryption": [{"default_kms_key_name": "projects/p/locations/asia-southeast1/keyRings/r/cryptoKeys/k"}],
						"labels": base_tags,
					},
				},
			},
		],
	}
	count(main.deny) == 0 with input as plan
}

test_missing_required_tag_denied if {
	plan := {
		"resource_changes": [{
			"address": "aws_s3_bucket.bad",
			"type": "aws_s3_bucket",
			"change": {
				"actions": ["create"],
				"after": {"tags": {"owner": "platform-core", "env": "dev"}},
			},
		}],
	}
	msgs := main.deny with input as plan
	count(msgs) == 1
}

test_disallowed_region_denied if {
	plan := {
		"variables": {"region": {"value": "ap-south-99"}},
		"resource_changes": [],
	}
	msgs := main.deny with input as plan
	count(msgs) == 1
}

test_unencrypted_and_public_rds_denied if {
	plan := {
		"resource_changes": [{
			"address": "aws_db_instance.unsafe",
			"type": "aws_db_instance",
			"change": {
				"actions": ["create"],
				"after": {
					"region": "ap-southeast-1",
					"storage_encrypted": false,
					"publicly_accessible": true,
					"tags": base_tags,
				},
			},
		}],
	}
	msgs := main.deny with input as plan
	count(msgs) == 2
}

test_public_gcp_bucket_denied if {
	plan := {
		"resource_changes": [{
			"address": "google_storage_bucket_iam_member.public",
			"type": "google_storage_bucket_iam_member",
			"change": {
				"actions": ["create"],
				"after": {"member": "allUsers"},
			},
		}],
	}
	msgs := main.deny with input as plan
	count(msgs) == 1
}
