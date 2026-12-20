variable "name" {
  description = "Name tag of the server. Ansible's AWS inventory finds the host by it."
  type        = string
}

variable "vpc_id" {
  description = "VPC for the security group."
  type        = string
}

variable "subnet_id" {
  description = "Public subnet for the server."
  type        = string
}

variable "backup_bucket" {
  description = "Bucket with project 08's snapshots (infra/backup-bucket). The server can list, read and add, never delete."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.backup_bucket))
    error_message = "backup_bucket must be a bucket name, not a URI or an ARN."
  }
}

variable "instance_type" {
  description = "Instance type (x86_64, to match the image project 01 publishes)."
  type        = string
  default     = "t3.small"
}

variable "root_volume_gb" {
  description = "Size of the encrypted root volume."
  type        = number
  default     = 20
}

variable "app_port" {
  description = "Port the release-tracker container is published on."
  type        = number
  default     = 8080
}

variable "ingress_cidrs" {
  description = "CIDRs allowed to reach the app port."
  type        = list(string)
}
