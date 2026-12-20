# Plan-level tests against a mocked AWS provider: no credentials, nothing created.
#   cd projects/02-aws-terraform-platform/modules/ec2-host
#   terraform init -backend=false && terraform test

mock_provider "aws" {
  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}"
    }
  }
  mock_data "aws_partition" {
    defaults = {
      partition = "aws"
    }
  }
}

variables {
  name          = "test-host"
  vpc_id        = "vpc-test"
  subnet_id     = "subnet-test"
  backup_bucket = "test-snapshots"
  ingress_cidrs = ["203.0.113.0/24"]
}

run "only_the_app_port_is_open_and_never_ssh" {
  command = plan

  assert {
    condition     = length(aws_vpc_security_group_ingress_rule.app) == 1 && alltrue([for r in aws_vpc_security_group_ingress_rule.app : r.from_port == 8080 && r.to_port == 8080])
    error_message = "The app port must be the only way in."
  }
}

run "metadata_needs_a_token_and_the_disk_is_encrypted" {
  command = plan

  assert {
    condition     = aws_instance.this.metadata_options[0].http_tokens == "required" && aws_instance.this.metadata_options[0].http_put_response_hop_limit == 2
    error_message = "IMDSv2 must be required, with the hop the recovery container needs."
  }

  assert {
    condition     = aws_instance.this.root_block_device[0].encrypted
    error_message = "The root volume must be encrypted."
  }
}

run "the_host_carries_the_name_tag_ansible_looks_for" {
  command = plan

  assert {
    condition     = aws_instance.this.tags["Name"] == "test-host"
    error_message = "Ansible's inventory finds the server by its Name tag."
  }
}

run "the_server_can_never_delete_a_snapshot" {
  command = plan

  assert {
    condition     = !anytrue([for s in data.aws_iam_policy_document.snapshots.statement : anytrue([for a in s.actions : strcontains(lower(a), "delete") || a == "s3:*" || a == "*"])])
    error_message = "The instance role must not be able to delete snapshots."
  }
}

run "rejects_a_bucket_uri" {
  command = plan

  variables {
    backup_bucket = "s3://test-snapshots"
  }

  expect_failures = [var.backup_bucket]
}
