# One CloudWatch page for this environment: is the site up, how much traffic and how many errors, how
# the server is holding up, whether the nightly backup ran, and the state of every alarm.
# Console: CloudWatch > Dashboards > <name>. No extra cost within the first three dashboards.
locals {
  dash_ns  = local.metric_namespace
  dash_env = var.name
  dash_alarms = concat(
    [
      "${var.name}-system-check-failed",
      "${var.name}-instance-check-failed",
      "${var.name}-cpu-credits-low",
    ],
    var.always_on ? ["${var.name}-backup-missing", "${var.name}-error-fast-burn", "${var.name}-error-slow-burn"] : [],
    local.probe_on ? ["${var.name}-app-down"] : [],
  )
}

resource "aws_cloudwatch_dashboard" "this" {
  dashboard_name = var.name

  dashboard_body = jsonencode({
    widgets = [
      {
        type = "text", x = 0, y = 0, width = 24, height = 2
        properties = {
          markdown = "# ${var.name}\nSite checks come from outside the server. A paused dev server shows gaps, not errors. Runbooks: `docs/operations/runbooks/`."
        }
      },
      {
        type = "alarm", x = 0, y = 2, width = 24, height = 3
        properties = {
          title  = "Alarms"
          alarms = [for n in local.dash_alarms : "arn:aws:cloudwatch:${local.region}:${local.account_id}:alarm:${n}"]
        }
      },
      {
        type = "metric", x = 0, y = 5, width = 12, height = 6
        properties = {
          title  = "Site up (1 = answering /health)"
          region = local.region
          view   = "timeSeries"
          stat   = "Minimum"
          period = 60
          yAxis  = { left = { min = 0, max = 1.2 } }
          metrics = [
            [local.dash_ns, "SiteUp", "Environment", local.dash_env],
          ]
        }
      },
      {
        type = "metric", x = 12, y = 5, width = 12, height = 6
        properties = {
          title  = "Requests, server errors and slow requests (5 min)"
          region = local.region
          view   = "timeSeries"
          stat   = "Sum"
          period = 300
          metrics = [
            [local.dash_ns, "Requests", "Environment", local.dash_env],
            [local.dash_ns, "ServerErrors", "Environment", local.dash_env],
            [local.dash_ns, "SlowRequests", "Environment", local.dash_env],
          ]
        }
      },
      {
        type = "metric", x = 0, y = 11, width = 12, height = 6
        properties = {
          title  = "Server CPU (%)"
          region = local.region
          view   = "timeSeries"
          stat   = "Average"
          period = 300
          yAxis  = { left = { min = 0, max = 100 } }
          metrics = [
            ["AWS/EC2", "CPUUtilization", "InstanceId", aws_instance.this.id],
          ]
        }
      },
      {
        type = "metric", x = 12, y = 11, width = 12, height = 6
        properties = {
          title  = "CPU credit balance (a t3.micro slows down at zero)"
          region = local.region
          view   = "timeSeries"
          stat   = "Minimum"
          period = 300
          metrics = [
            ["AWS/EC2", "CPUCreditBalance", "InstanceId", aws_instance.this.id],
          ]
        }
      },
      {
        type = "metric", x = 0, y = 17, width = 24, height = 5
        properties = {
          title  = "Backups that ran and verified (per day)"
          region = local.region
          view   = "bar"
          stat   = "Sum"
          period = 86400
          metrics = [
            [local.dash_ns, "BackupSucceeded", "Environment", local.dash_env],
          ]
        }
      },
    ]
  })
}
