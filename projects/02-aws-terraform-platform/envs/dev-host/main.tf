# The single-server layout: what FutIn runs today, next to the Fargate layout in envs/dev and envs/prod.
# Terraform makes the server, ../../ansible configures it, and project 08's host-rebuild-dev chains both with a restore.
terraform {
  required_version = ">= 1.11.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }

  # terraform init -backend-config=backend.hcl   (see backend.hcl.example)
  backend "s3" {}
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project     = "devops-portfolio"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }
}

locals {
  name = "release-tracker-dev-host" # ansible/inventory/aws_ec2.yml filters on this Name tag
}

module "network" {
  source = "../../modules/network"

  name               = local.name
  cidr_block         = "10.30.0.0/16"
  az_count           = 2
  enable_nat_gateway = false # the only server is in a public subnet, so a NAT gateway would cost money for nothing
}

module "host" {
  source = "../../modules/ec2-host"

  name          = local.name
  vpc_id        = module.network.vpc_id
  subnet_id     = module.network.public_subnet_ids[0]
  backup_bucket = var.backup_bucket
  ingress_cidrs = var.ingress_cidrs
}

# --- Inputs / outputs --------------------------------------------------------

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "backup_bucket" {
  description = "Name of project 08's snapshot bucket (infra/backup-bucket)."
  type        = string
}

variable "ingress_cidrs" {
  description = "CIDRs allowed to reach the app: your Prometheus, drpilot and yourself."
  type        = list(string)
}

output "url" {
  description = "SERVICE_URL for project 08's host-rebuild-dev playbook."
  value       = "http://${module.host.public_ip}:8080"
}
