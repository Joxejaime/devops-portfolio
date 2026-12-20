# Plan-level tests for the ECS service module, against a mocked AWS provider: no credentials, nothing created.
#   cd projects/02-aws-terraform-platform/modules/ecs-service
#   terraform init -backend=false && terraform test

mock_provider "aws" {
  # The apply run needs ARNs that pass the provider's format checks.
  mock_resource "aws_iam_role" {
    defaults = {
      arn = "arn:aws:iam::000000000000:role/test"
    }
  }

  mock_resource "aws_lb" {
    defaults = {
      arn        = "arn:aws:elasticloadbalancing:us-east-2:000000000000:loadbalancer/app/test/0"
      arn_suffix = "app/test/0"
    }
  }

  mock_resource "aws_lb_target_group" {
    defaults = {
      arn        = "arn:aws:elasticloadbalancing:us-east-2:000000000000:targetgroup/test/0"
      arn_suffix = "targetgroup/test/0"
    }
  }

  mock_resource "aws_ecs_task_definition" {
    defaults = {
      arn = "arn:aws:ecs:us-east-2:000000000000:task-definition/test:1"
    }
  }

  mock_resource "aws_ecs_cluster" {
    defaults = {
      arn = "arn:aws:ecs:us-east-2:000000000000:cluster/test"
    }
  }

  mock_data "aws_region" {
    defaults = {
      name = "us-east-2"
    }
  }

  mock_data "aws_iam_policy_document" {
    defaults = {
      json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}"
    }
  }
}

variables {
  name               = "test"
  vpc_id             = "vpc-test"
  public_subnet_ids  = ["subnet-pub-a", "subnet-pub-b"]
  private_subnet_ids = ["subnet-priv-a", "subnet-priv-b"]
  image              = "ghcr.io/example/release-tracker@sha256:0000000000000000000000000000000000000000000000000000000000000000"
}

run "dev_default_is_http_only" {
  command = plan

  assert {
    condition     = aws_lb_listener.main.port == 80 && aws_lb_listener.main.protocol == "HTTP"
    error_message = "Without a certificate the load balancer listens on HTTP 80 only."
  }

  assert {
    condition     = length(aws_lb_listener.http_redirect) == 0 && length(aws_vpc_security_group_ingress_rule.alb_http_redirect) == 0
    error_message = "There is nothing to redirect to without a certificate."
  }
}

run "a_certificate_turns_on_https_and_the_redirect" {
  command = plan

  variables {
    certificate_arn   = "arn:aws:acm:us-east-2:000000000000:certificate/test"
    alb_ingress_cidrs = ["198.51.100.0/24"]
  }

  assert {
    condition     = aws_lb_listener.main.port == 443 && aws_lb_listener.main.protocol == "HTTPS"
    error_message = "With a certificate the main listener must be HTTPS on 443."
  }

  assert {
    condition     = aws_lb_listener.main.ssl_policy == "ELBSecurityPolicy-TLS13-1-2-2021-06"
    error_message = "HTTPS must use the TLS 1.3 / 1.2 policy."
  }

  assert {
    condition     = length(aws_lb_listener.http_redirect) == 1 && one(aws_lb_listener.http_redirect).default_action[0].redirect[0].status_code == "HTTP_301"
    error_message = "HTTP must redirect to HTTPS."
  }

  assert {
    condition     = keys(aws_vpc_security_group_ingress_rule.alb_listener) == ["198.51.100.0/24"]
    error_message = "Only the CIDRs given may reach the listener."
  }
}

run "the_container_runs_hardened" {
  command = plan

  variables {
    environment_variables = { LOG_LEVEL = "info" }
  }

  assert {
    condition     = jsondecode(aws_ecs_task_definition.this.container_definitions)[0].readonlyRootFilesystem == true
    error_message = "The root filesystem must be read-only."
  }

  assert {
    condition     = jsondecode(aws_ecs_task_definition.this.container_definitions)[0].user == "10001:10001"
    error_message = "The container must not run as root."
  }

  assert {
    condition     = toset([for e in jsondecode(aws_ecs_task_definition.this.container_definitions)[0].environment : "${e.name}=${e.value}"]) == toset(["PORT=8080", "LOG_LEVEL=info"])
    error_message = "PORT is always set, and the plain variables are passed through."
  }

  assert {
    condition     = jsondecode(aws_ecs_task_definition.this.container_definitions)[0].logConfiguration.options["awslogs-group"] == "/ecs/test"
    error_message = "Logs go to the module's own log group."
  }
}

run "tasks_stay_private_and_a_bad_release_rolls_back" {
  command = plan

  assert {
    condition     = aws_ecs_service.this.network_configuration[0].assign_public_ip == false && toset(aws_ecs_service.this.network_configuration[0].subnets) == toset(["subnet-priv-a", "subnet-priv-b"])
    error_message = "Tasks run in the private subnets without public addresses."
  }

  assert {
    condition     = aws_ecs_service.this.deployment_circuit_breaker[0].enable && aws_ecs_service.this.deployment_circuit_breaker[0].rollback
    error_message = "A deployment whose tasks never become healthy must roll back."
  }

  assert {
    condition     = aws_ecs_service.this.deployment_minimum_healthy_percent == 100
    error_message = "A deployment must not take healthy tasks away first."
  }
}

run "tasks_accept_traffic_from_the_load_balancer_only" {
  assert {
    condition     = aws_vpc_security_group_ingress_rule.tasks_from_alb.referenced_security_group_id == aws_security_group.alb.id && aws_vpc_security_group_ingress_rule.tasks_from_alb.cidr_ipv4 == null
    error_message = "The tasks' only way in is from the load balancer's security group."
  }

  assert {
    condition     = aws_vpc_security_group_egress_rule.alb_to_tasks.referenced_security_group_id == aws_security_group.tasks.id
    error_message = "The load balancer may forward to the tasks only."
  }
}

run "alarms_notify_only_when_a_topic_is_given" {
  command = plan

  assert {
    condition     = length(aws_cloudwatch_metric_alarm.alb_5xx.alarm_actions) == 0
    error_message = "Without a topic the alarms have no actions."
  }
}

run "alarms_notify_the_topic" {
  command = plan

  variables {
    alarm_sns_topic_arn = "arn:aws:sns:us-east-2:000000000000:alerts"
  }

  assert {
    condition     = toset(aws_cloudwatch_metric_alarm.alb_5xx.alarm_actions) == toset(["arn:aws:sns:us-east-2:000000000000:alerts"]) && toset(aws_cloudwatch_metric_alarm.unhealthy_hosts.ok_actions) == toset(["arn:aws:sns:us-east-2:000000000000:alerts"])
    error_message = "Both alarms notify the topic when they fire and when they clear."
  }
}

run "latest_is_refused" {
  command = plan

  variables {
    image = "ghcr.io/example/release-tracker:latest"
  }

  expect_failures = [var.image]
}

run "an_untagged_image_is_refused" {
  command = plan

  variables {
    image = "release-tracker"
  }

  expect_failures = [var.image]
}
