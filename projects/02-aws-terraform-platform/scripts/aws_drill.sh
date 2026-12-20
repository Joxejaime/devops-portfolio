#!/usr/bin/env bash
# Applies envs/prod to a real AWS account, proves it works, and deletes it again. It costs money: about $0.25 an hour.
#
#   IMAGE_A=ghcr.io/owner/release-tracker@sha256:... IMAGE_B=...@sha256:... AWS_REGION=us-east-2 \
#     ./scripts/aws_drill.sh <empty work dir>
#
#   1. apply: three zones, HTTPS with a certificate made for the run, tasks without public addresses
#   2. roll out release B while requests run
#   3. roll out an image that does not exist: the deployment circuit breaker must bring release B back
#   4. stop one of the two tasks: the service must replace it
#   5. destroy, then look for anything left behind
#
# Terraform state stays in the work dir. The load balancer accepts only this machine's address.
# Whatever happens, the exit trap destroys the environment. LOGIN, if set, is a command that prints fresh credentials.
set -uo pipefail
export MSYS_NO_PATHCONV=1 AWS_PAGER="" AWS_DEFAULT_REGION="${AWS_REGION:?set AWS_REGION}"
: "${IMAGE_A:?}" "${IMAGE_B:?}"
HERE=$(cd "$(dirname "$0")/.." && pwd)
WORK=${1:?usage: aws_drill.sh <empty work dir>}
NAME=release-tracker-prod HOST=release-tracker.example.com
STARTED=$SECONDS cert="" prober=""

step() { printf '\n=== [%4ds] %s\n' $((SECONDS - STARTED)) "$*"; }
login() { [ -z "${LOGIN:-}" ] || eval "$(eval "$LOGIN")"; }
tf() { login; terraform -chdir="$WORK/tf/envs/prod" "$@"; }
apply() { # apply <image> <version>
  tf apply -input=false -auto-approve -no-color -var "region=$AWS_REGION" -var "image=$1" -var "app_version=$2" \
    -var "certificate_arn=$cert" -var "alb_ingress_cidrs=[\"$address/32\"]" >"$WORK/apply-$2.log" 2>&1 ||
    { grep -A8 Error "$WORK/apply-$2.log"; return 1; }
  grep -E '^Apply complete' "$WORK/apply-$2.log"
}
# shellcheck disable=SC2086
request() { curl ${CURL_FLAGS:-} -sS --max-time 5 --cacert "$WORK/tls.crt" --connect-to "$HOST:443:$alb:443" "https://$HOST$1" "${@:2}"; }
version() { request /metrics 2>/dev/null | sed -n 's/^app_info{.*version="\([^"]*\)".*/\1/p'; }
settled_on() { # 20 answers in a row from version $1, within $2 seconds
  local streak=0 deadline=$((SECONDS + $2))
  while [ "$SECONDS" -lt "$deadline" ]; do
    if [ "$(version)" = "$1" ]; then streak=$((streak + 1)); else streak=0; fi
    [ "$streak" -eq 20 ] && return 0
    [ "$streak" -gt 0 ] || sleep 1
  done
  echo "never settled on $1, last answer: $(version)"; return 1
}
service() { aws ecs describe-services --cluster "$NAME" --services "$NAME" --query "services[0].$1" --output text; }
tasks() { aws ecs list-tasks --cluster "$NAME" --desired-status RUNNING --query 'taskArns[]' --output text; }
start_probe() {
  : >"$WORK/probe.log"
  (while true; do
    request /healthz -o /dev/null -w '%{http_code}\n' 2>/dev/null >>"$WORK/probe.log" || true
    sleep 0.2
  done) &
  prober=$!
}
stop_probe() { # 000 means the request never got an answer, which can also be this machine's own connection
  kill "$prober" 2>/dev/null || true
  wait "$prober" 2>/dev/null || true
  prober=""
  echo "requests meanwhile: $(sort "$WORK/probe.log" | uniq -c | awk '{printf "%s x %s  ", $1, $2}')"
}

cleanup() {
  local code=$? left
  trap - EXIT INT TERM
  set +e # nothing may stop the cleanup half way
  [ -z "$prober" ] || kill "$prober" 2>/dev/null
  step "5. Destroy"
  login
  local began=$SECONDS lb
  # Production protects its load balancer from deletion, so taking it down is a deliberate extra step.
  lb=$(aws elbv2 describe-load-balancers --names "$NAME" --query 'LoadBalancers[0].LoadBalancerArn' --output text 2>/dev/null)
  case "$lb" in arn:*) aws elbv2 modify-load-balancer-attributes --load-balancer-arn "$lb" \
    --attributes Key=deletion_protection.enabled,Value=false >/dev/null ;; esac
  for attempt in 1 2 3; do
    tf destroy -input=false -auto-approve -no-color -var "region=$AWS_REGION" -var "image=$IMAGE_A" \
      -var "certificate_arn=${cert:-arn:aws:acm:none}" >"$WORK/destroy-$attempt.log" 2>&1 && break
    grep -A8 Error "$WORK/destroy-$attempt.log"; sleep 15
  done
  grep -hE '^Destroy complete' "$WORK"/destroy-*.log | tail -1
  login
  [ -z "$cert" ] || aws acm delete-certificate --certificate-arn "$cert"
  aws logs delete-log-group --log-group-name "/aws/ecs/containerinsights/$NAME/performance" 2>/dev/null
  echo "destroyed in $((SECONDS - began))s"
  left=$(
    tf state list
    aws ec2 describe-vpcs --filters "Name=tag:Project,Values=devops-portfolio" --query 'Vpcs[].VpcId' --output text
    aws ec2 describe-nat-gateways --filter "Name=tag:Project,Values=devops-portfolio" "Name=state,Values=pending,available,deleting" --query 'NatGateways[].NatGatewayId' --output text
    aws ec2 describe-addresses --filters "Name=tag:Project,Values=devops-portfolio" --query 'Addresses[].AllocationId' --output text
    aws ecs list-clusters --output text | grep -F "$NAME"
    aws elbv2 describe-load-balancers --query "LoadBalancers[?LoadBalancerName=='$NAME'].LoadBalancerName" --output text
    aws logs describe-log-groups --query "logGroups[?contains(logGroupName, '$NAME')].logGroupName" --output text
  )
  if [ -n "$(tr -d '[:space:]' <<<"$left")" ]; then echo "LEFT BEHIND:"; echo "$left"; code=1; else echo "nothing left behind"; fi
  step "finished with exit code $code"
  exit "$code"
}

set -e
[ ! -e "$WORK/tf" ] || { echo "$WORK already holds a run"; exit 1; }
mkdir -p "$WORK/tf"
cp -r "$HERE/envs" "$HERE/modules" "$WORK/tf/"
printf 'terraform {\n  backend "local" {}\n}\n' >"$WORK/tf/envs/prod/backend_override.tf"
address=$(curl -fsS https://checkip.amazonaws.com)
login
tf init -input=false >"$WORK/init.log"
trap cleanup EXIT INT TERM

step "1. Apply production: three zones, HTTPS"
(cd "$WORK" && openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=$HOST" -addext "subjectAltName=DNS:$HOST" \
  -keyout tls.key -out tls.crt 2>/dev/null)
cert=$(cd "$WORK" && aws acm import-certificate --certificate fileb://tls.crt --private-key fileb://tls.key --query CertificateArn --output text)
began=$SECONDS
apply "$IMAGE_A" release-a
alb=$(tf output -raw url); alb=${alb#https://}
settled_on release-a 600
echo "serving over HTTPS $((SECONDS - began))s after apply started"
echo "redirect from HTTP: $(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://$alb/healthz")"
login
aws ecs wait services-stable --cluster "$NAME" --services "$NAME"
echo "load balancer zones: $(aws elbv2 describe-load-balancers --names "$NAME" --query 'LoadBalancers[0].AvailabilityZones[].ZoneName' --output text)"
# shellcheck disable=SC2046
echo "task zones: $(aws ecs describe-tasks --cluster "$NAME" --tasks $(tasks) --query 'tasks[].availabilityZone' --output text)"
# shellcheck disable=SC2046
interfaces=$(aws ecs describe-tasks --cluster "$NAME" --tasks $(tasks) --query "tasks[].attachments[].details[?name=='networkInterfaceId'].value[]" --output text)
# shellcheck disable=SC2086
public=$(aws ec2 describe-network-interfaces --network-interface-ids $interfaces --query 'NetworkInterfaces[].Association.PublicIp' --output text)
[ -z "$public" ] || { echo "a task has a public address"; exit 1; }
echo "public addresses on tasks: none"

step "2. Roll out release B while requests run"
start_probe
began=$SECONDS
apply "$IMAGE_B" release-b
settled_on release-b 900
echo "release B answers every request $((SECONDS - began))s after apply started"
aws ecs wait services-stable --cluster "$NAME" --services "$NAME"
stop_probe

step "3. Roll out an image that does not exist"
good=$(service taskDefinition)
start_probe
began=$SECONDS
apply "${IMAGE_B%@*}@sha256:$(printf '0%.0s' {1..64})" release-broken
[ "$(service taskDefinition)" != "$good" ] || { echo "the broken release was never deployed"; exit 1; }
for _ in $(seq 1 120); do
  login
  [ "$(service taskDefinition)" != "$good" ] || break
  sleep 10
done
[ "$(service taskDefinition)" = "$good" ] || { echo "the circuit breaker never rolled back"; service 'events[:8].message'; exit 1; }
echo "rolled back by itself after $((SECONDS - began))s: $(service "events[?contains(message, 'rolling back')].message | [0]" | sed -E 's/arn:[^ ]*//g; s/ecs-svc[^ )]*//g')"
aws ecs wait services-stable --cluster "$NAME" --services "$NAME"
settled_on release-b 120
echo "still serving release B, service stable $((SECONDS - began))s after apply started"
stop_probe

step "4. Stop one of the two tasks"
login
victim=$(tasks | awk '{print $1}')
before=$(tasks)
group=$(aws elbv2 describe-target-groups --names "$NAME" --query 'TargetGroups[0].TargetGroupArn' --output text)
start_probe
began=$SECONDS
aws ecs stop-task --cluster "$NAME" --task "$victim" --reason "drill" >/dev/null
replaced=""
for _ in $(seq 1 100); do
  # Only a task that did not exist before counts: the stopped one can still look healthy for a few seconds.
  new=$(tasks | tr '\t' '\n' | grep -vxF "$(tr '\t' '\n' <<<"$before")" | head -1 || true)
  if [ -n "$new" ]; then
    ip=$(aws ecs describe-tasks --cluster "$NAME" --tasks "$new" --query "tasks[0].attachments[0].details[?name=='privateIPv4Address'].value | [0]" --output text)
    state=$(aws elbv2 describe-target-health --target-group-arn "$group" \
      --query "TargetHealthDescriptions[?Target.Id=='$ip'].TargetHealth.State | [0]" --output text)
    [ "$state" = healthy ] && { replaced=yes; break; }
  fi
  sleep 2
done
[ -n "$replaced" ] || { echo "no replacement became healthy"; exit 1; }
echo "a new task is healthy behind the load balancer $((SECONDS - began))s after the stop"
sleep 5
stop_probe
echo "alarms: $(aws cloudwatch describe-alarms --alarm-name-prefix "$NAME" --query 'MetricAlarms[].[AlarmName,StateValue]' --output text | tr '\t\n' '= ')"
