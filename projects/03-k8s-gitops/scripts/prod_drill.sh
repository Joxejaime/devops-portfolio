#!/usr/bin/env bash
# Production sync, promotion and rollback, on a throwaway cluster with Argo CD and ingress-nginx installed.
#
#   1. The prod application is registered and must NOT deploy anything by itself.
#   2. A person's `argocd app sync` deploys release A: three replicas in three zones, served over TLS.
#   3. A commit promotes release B. Argo CD must report OutOfSync and leave release A running until the next sync.
#   4. `git revert` plus a sync brings release A back.
#
# HTTPS requests run during 3 and 4 and every answer is counted. Argo CD reads a private copy of the
# repository served from this machine, so the drill can commit and revert without touching GitHub. The manifests are
# the committed ones; only the repository URL and the prod image digest are changed in that copy.
set -euo pipefail

HERE=$(cd "$(dirname "$0")/.." && pwd)
APP=release-tracker-prod # the application and its namespace share a name
HOST=release-tracker.example.com
IMAGE=ghcr.io/joxejaime/release-tracker
OVERLAY=projects/03-k8s-gitops/k8s/overlays/prod/kustomization.yaml
SUMMARY=${GITHUB_STEP_SUMMARY:-/dev/stdout}
# Two images that workflow 01 published and signed: the first one promoted to dev (#106), and the one dev runs now.
RELEASE_A=sha256:b23962e2fca9400a494567e403e2df78d00666e805143365421a0f5b882708ff
RELEASE_B=$(sed -n 's/.*digest: *//p' "$HERE/k8s/overlays/dev/kustomization.yaml")
[[ "$RELEASE_B" =~ ^sha256:[0-9a-f]{64}$ && "$RELEASE_B" != "$RELEASE_A" ]] || { echo "dev must pin a digest other than $RELEASE_A"; exit 1; }

work=$(mktemp -d)
repo=$work/git/portfolio
probe_log=$work/probe.log
pids=()
cleanup() { for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT

step() { echo; echo "=== $*"; }
app_field() { kubectl -n argocd get application "$APP" -o jsonpath="{$1}"; }
request() { curl -sS --max-time 5 --cacert "$work/tls.crt" --resolve "$HOST:443:127.0.0.1" "https://$HOST$1" "${@:2}"; }
# /metrics is not public, so the drill reads the running version through an Ingress of its own, on another host name.
version() { curl -sS --max-time 5 --resolve "drill.example.com:80:127.0.0.1" http://drill.example.com/metrics | sed -n 's/^app_info{version="\(.*\)"} 1$/\1/p'; }

set_release() { # commit a prod image digest to the private copy, like a merged promotion pull request
  sed -i -E "s#^( *)(newTag|digest): .*#\1digest: $1#" "$repo/$OVERLAY"
  grep -q "digest: $1" "$repo/$OVERLAY"
  git -C "$repo" commit -qam "promote(prod): $1"
}

refresh_until() { # ask Argo CD to look at Git again and wait for a sync status
  kubectl -n argocd annotate application "$APP" argocd.argoproj.io/refresh=hard --overwrite >/dev/null
  for _ in $(seq 1 60); do
    if [ "$(app_field .status.sync.status)" = "$1" ] &&
      [ "$(app_field .status.sync.revision)" = "$(git -C "$repo" rev-parse HEAD)" ]; then return 0; fi
    sleep 2
  done
  echo "the application never became $1 at the newest commit"
  kubectl -n argocd describe application "$APP"
  return 1
}

settled_on() { # wait until 20 answers in a row come from version $1: old pods keep answering while they drain
  local streak=0 deadline=$((SECONDS + 90))
  while [ "$SECONDS" -lt "$deadline" ]; do
    if [ "$(version 2>/dev/null)" = "$1" ]; then streak=$((streak + 1)); else streak=0; fi
    [ "$streak" -eq 20 ] && return 0
    sleep 0.1
  done
  echo "still not settled on $1, last answer: $(version)"
  kubectl -n "$APP" get pods -o wide
  return 1
}

person_syncs() { # what the README tells a person to run; sets $took, in seconds
  local started=$SECONDS running
  argocd app sync "$APP" --core --timeout 300 >"$work/sync.log" 2>&1 || { cat "$work/sync.log"; return 1; }
  argocd app wait "$APP" --core --sync --health --timeout 300 >"$work/wait.log" 2>&1 || { cat "$work/wait.log"; return 1; }
  kubectl -n "$APP" rollout status deployment/release-tracker --timeout=120s >/dev/null
  running=$(kubectl -n "$APP" get deployment release-tracker -o jsonpath='{.spec.template.spec.containers[0].image}')
  [ "$running" = "$IMAGE@$1" ] || { echo "synced, but the Deployment runs $running"; return 1; }
  [ -z "${2:-}" ] || settled_on "$2"
  took=$((SECONDS - started))
}

step "Serve a private copy of the repository to Argo CD"
mkdir -p "$repo/projects"
cp -r "$HERE" "$repo/projects/03-k8s-gitops"
git -C "$repo" init -q -b main
git -C "$repo" config user.name drill
git -C "$repo" config user.email drill@example.com
git -C "$repo" add -A
git -C "$repo" commit -qm "copy of the commit under test"
set_release "$RELEASE_A"
gateway=$(docker network inspect kind -f '{{range .IPAM.Config}}{{println .Gateway}}{{end}}' | grep -m1 -E '^[0-9.]+$')
git daemon --base-path="$work/git" --export-all --reuseaddr --listen="$gateway" &
pids+=($!)
url="git://$gateway/portfolio"
for _ in $(seq 1 20); do git ls-remote "$url" >/dev/null 2>&1 && break; sleep 0.5; done
git ls-remote "$url" main

step "1. Register the prod application; nothing may deploy by itself"
kubectl config set-context --current --namespace=argocd >/dev/null # argocd --core reads the current namespace
for file in project application-prod; do
  sed "s#https://github.com/Joxejaime/devops-portfolio.git#$url#" "$HERE/argocd/$file.yaml" | kubectl apply -f -
done
refresh_until OutOfSync
sleep 30 # far longer than dev's automated sync needs to start
if kubectl get namespace "$APP" >/dev/null 2>&1; then echo "prod deployed without a person"; exit 1; fi
echo "OutOfSync after 30 s and no namespace: production waits for a person"

step "2. A person syncs release A"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=$HOST" -addext "subjectAltName=DNS:$HOST" \
  -keyout "$work/tls.key" -out "$work/tls.crt" 2>/dev/null
person_syncs "$RELEASE_A"
first_sync=$took
kubectl -n "$APP" create secret tls release-tracker-tls --cert="$work/tls.crt" --key="$work/tls.key"
zones=$(kubectl -n "$APP" get pods -l app.kubernetes.io/name=release-tracker -o jsonpath='{range .items[*]}{.spec.nodeName}{"\n"}{end}' | sort -u | wc -l)
[ "$zones" -eq 3 ] || { echo "expected three replicas in three zones, found $zones"; exit 1; }
kubectl -n "$APP" create ingress drill-version --class=nginx --rule="drill.example.com/metrics=release-tracker:http"
for _ in $(seq 1 60); do version 2>/dev/null | grep -q . && break; sleep 1; done
for _ in $(seq 1 60); do request /healthz -f >/dev/null 2>&1 && break; sleep 1; done
version_a=$(version)
[ -n "$version_a" ] || { echo "no version from the pods"; exit 1; }
request /healthz -f >/dev/null || { echo "no answer over HTTPS"; exit 1; }
metrics=$(request /metrics -o /dev/null -w '%{http_code}')
[ "$metrics" = 404 ] || { echo "/metrics should not be public, got $metrics"; exit 1; }
api=$(request /api/deployments -o /dev/null -w '%{http_code}')
[ "$api" = 200 ] || { echo "the API should be public, got $api"; exit 1; }
echo "public: /api answers $api, /metrics answers $metrics"
redirect=$(curl -s -o /dev/null -w '%{http_code}' --resolve "$HOST:80:127.0.0.1" "http://$HOST/healthz")
[ "$redirect" = 308 ] || { echo "plain HTTP should redirect, got $redirect"; exit 1; }
echo "Synced and Healthy in ${first_sync}s, 3 zones, TLS verified, HTTP redirects ($redirect), version $version_a"

step "The default-deny policy is enforced: another namespace cannot reach the pods"
pod_ip=$(kubectl -n "$APP" get pods -l app.kubernetes.io/name=release-tracker -o jsonpath='{.items[0].status.podIP}')
blocked=$(kubectl -n default run stranger --rm -i --quiet --restart=Never --image=curlimages/curl:8.11.1 -- \
  sh -c "curl -s --max-time 5 http://$pod_ip:8080/healthz >/dev/null && echo reached || echo blocked" | tr -d '\r')
[ "$blocked" = blocked ] || { echo "expected the request to be blocked, got: $blocked"; exit 1; }
echo "$blocked"

step "3. Promote release B while requests run"
(while true; do
  request /healthz -o /dev/null -w '%{http_code}\n' 2>/dev/null >>"$probe_log" || true
  sleep 0.1
done) &
prober=$!
pids+=("$prober")
set_release "$RELEASE_B"
refresh_until OutOfSync
sleep 30
[ "$(version)" = "$version_a" ] || { echo "prod changed before anyone synced"; exit 1; }
echo "merged but not synced: still serving $version_a"
version_b=$(kubectl -n default run version-b --rm -i --quiet --restart=Never \
  --image="$IMAGE@$RELEASE_B" --command -- python -c 'import os; print(os.environ["APP_VERSION"])' | tr -d '\r')
[ -n "$version_b" ] && [ "$version_b" != "$version_a" ] || { echo "the two releases must differ (got '$version_b')"; exit 1; }
person_syncs "$RELEASE_B" "$version_b"
promote=$took
echo "now serving $version_b after ${promote}s"

step "4. Roll back with git revert"
git -C "$repo" revert --no-edit HEAD >/dev/null
refresh_until OutOfSync
person_syncs "$RELEASE_A" "$version_a"
rollback=$took
echo "serving $version_a again after ${rollback}s"
sleep 5
kill "$prober"

total=$(wc -l <"$probe_log")
failed=$(grep -vc '^200$' "$probe_log" || true)
echo "requests during promotion and rollback: $total, not answered with 200: $failed"
{
  echo "### Production sync, promotion and rollback on kind"
  echo
  echo "| Step | Result |"
  echo "|---|---|"
  echo "| Registered | \`OutOfSync\`, nothing deployed until a person synced |"
  echo "| First sync | Synced and Healthy in ${first_sync} s, 3 replicas in 3 zones, HTTPS with a verified certificate, /metrics not public |"
  echo "| Default-deny policy | a pod in another namespace was blocked |"
  echo "| Promotion | stayed on release A until synced, then release B in ${promote} s |"
  echo "| Rollback | \`git revert\` and a sync: release A back in ${rollback} s |"
  echo "| Requests during both | ${total}, of which ${failed} were not answered with 200 |"
} >>"$SUMMARY"
[ "$failed" -eq 0 ] || { sort "$probe_log" | uniq -c; echo "requests were lost during a rollout"; exit 1; }
