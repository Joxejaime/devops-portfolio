# Plan-level tests for the network module. They run against a mocked AWS
# provider, so they need no credentials and create nothing.
#   cd projects/02-aws-terraform-platform/modules/network
#   terraform init -backend=false && terraform test

mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = {
      names = ["us-east-2a", "us-east-2b", "us-east-2c"]
    }
  }

  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}"
    }
  }
}

variables {
  name = "test"
}

run "defaults_span_two_zones_with_one_shared_nat" {
  command = plan

  assert {
    condition     = length(aws_subnet.public) == 2 && length(aws_subnet.private) == 2
    error_message = "The default is two public and two private subnets."
  }

  assert {
    condition     = length(aws_nat_gateway.this) == 1 && length(aws_eip.nat) == 1
    error_message = "single_nat_gateway defaults to true, so there must be exactly one NAT gateway and one Elastic IP."
  }

  assert {
    condition     = length(aws_route.private_nat) == 2
    error_message = "Every private route table needs a default route through the NAT gateway."
  }
}

run "subnets_are_carved_from_the_vpc_cidr_without_overlap" {
  command = plan

  assert {
    condition     = aws_subnet.public[0].cidr_block == "10.20.0.0/20" && aws_subnet.public[1].cidr_block == "10.20.16.0/20"
    error_message = "Public subnets must be the first /20 blocks of the VPC."
  }

  assert {
    condition     = aws_subnet.private[0].cidr_block == "10.20.128.0/20" && aws_subnet.private[1].cidr_block == "10.20.144.0/20"
    error_message = "Private subnets must start at the ninth /20 block."
  }
}

run "public_subnets_never_hand_out_public_ips_by_default" {
  command = plan

  assert {
    condition     = alltrue([for s in aws_subnet.public : s.map_public_ip_on_launch == false])
    error_message = "map_public_ip_on_launch must stay false on public subnets."
  }
}

run "one_nat_per_zone_when_resilience_is_requested" {
  command = plan

  variables {
    az_count           = 3
    single_nat_gateway = false
  }

  assert {
    condition     = length(aws_nat_gateway.this) == 3 && length(aws_eip.nat) == 3
    error_message = "single_nat_gateway = false must create one NAT gateway per zone."
  }

  assert {
    condition     = length(aws_subnet.public) == 3 && length(aws_subnet.private) == 3
    error_message = "az_count = 3 must create three subnets per tier."
  }
}

run "no_nat_gateway_when_disabled" {
  command = plan

  variables {
    enable_nat_gateway = false
  }

  assert {
    condition     = length(aws_nat_gateway.this) == 0 && length(aws_eip.nat) == 0 && length(aws_route.private_nat) == 0
    error_message = "enable_nat_gateway = false must create no NAT gateway, no Elastic IP and no private default route."
  }
}

run "flow_logs_retention_follows_the_variable" {
  command = plan

  variables {
    flow_log_retention_days = 7
  }

  assert {
    condition     = aws_cloudwatch_log_group.flow.retention_in_days == 7
    error_message = "Flow log retention must come from flow_log_retention_days."
  }
}

run "rejects_a_vpc_that_is_not_a_slash_16" {
  command = plan

  variables {
    cidr_block = "10.20.0.0/24"
  }

  expect_failures = [var.cidr_block]
}

run "rejects_a_single_zone" {
  command = plan

  variables {
    az_count = 1
  }

  expect_failures = [var.az_count]
}
