#!/usr/bin/env bash
# Use the platform the way a developer would, up to a running service: scaffold one service per tier, build the
# generated image, hold it to the generated CI's own vulnerability gate, and apply the generated manifests,
# unedited, to a namespace that enforces the "restricted" Pod Security profile.
#
# Needs docker, kind (a cluster named by $CLUSTER), kubectl and the platformctl requirements.
set -euo pipefail

CLUSTER=${CLUSTER:-golden-path}
NS=golden-path
SUMMARY=${GITHUB_STEP_SUMMARY:-/dev/stdout}
work=$(mktemp -d)

vulnerabilities() { # fixable HIGH and CRITICAL findings in image $1; same scanner and flags as the generated CI
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$work/trivy:/root/.cache/trivy" \
    aquasec/trivy:0.57.1 image --quiet --severity HIGH,CRITICAL --ignore-unfixed --format json \
    --db-repository ghcr.io/aquasecurity/trivy-db:2 --db-repository public.ecr.aws/aquasecurity/trivy-db:2 "$1" |
    jq '[.Results[]?.Vulnerabilities[]?] | length'
}

# Ask for an eviction the way a node drain does. Prints the HTTP-style outcome.
evict() {
  kubectl create --raw "/api/v1/namespaces/$NS/pods/$1/eviction" -f - 2>&1 <<EOF || true
{"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": "$1", "namespace": "$NS"}}
EOF
}

kubectl create namespace "$NS"
kubectl label namespace "$NS" pod-security.kubernetes.io/enforce=restricted pod-security.kubernetes.io/enforce-version=latest

docker pull --quiet python:3.13-slim
base=$(vulnerabilities python:3.13-slim)
echo "base image python:3.13-slim: $base fixable HIGH/CRITICAL"

rows=""
for tier in critical standard best-effort; do
  name="demo-$tier"
  image="ghcr.io/joxejaime/$name:0.1.0"
  python -m platformctl new "$name" --owner team-demo --tier "$tier" --out "$work/$name"

  docker build --quiet --tag "$image" "$work/$name"
  found=$(vulnerabilities "$image")
  echo "$image: $found fixable HIGH/CRITICAL"
  [ "$found" -eq 0 ] || { echo "the generated image would fail the generated pipeline's own scan"; exit 1; }

  kind load docker-image "$image" --name "$CLUSTER"
  kubectl -n "$NS" apply -f "$work/$name/k8s/"
  kubectl -n "$NS" rollout status "deployment/$name" --timeout=120s
  ready=$(kubectl -n "$NS" get deployment "$name" -o jsonpath='{.status.readyReplicas}')

  # Through the Service, not the pod: the API server proxies to a ready endpoint.
  answer=$(kubectl get --raw "/api/v1/namespaces/$NS/services/$name:http/proxy/")
  [ "$(jq -r .service <<<"$answer")" = "$name" ] || { echo "unexpected answer: $answer"; exit 1; }

  # The container really is locked down, seen from inside.
  kubectl -n "$NS" exec "deployment/$name" -- python -c '
import errno, os
assert os.getuid() == 10001
try:
    open("/srv/probe", "w")
except OSError as e:
    assert e.errno == errno.EROFS, e
else:
    raise SystemExit("the root filesystem is writable")'

  # A drain may take pods down to the tier's floor and no further.
  outcome="no budget, by design"
  if kubectl -n "$NS" get pdb "$name" >/dev/null 2>&1; then
    for _ in $(seq 1 30); do
      [ "$(kubectl -n "$NS" get pdb "$name" -o jsonpath='{.status.disruptionsAllowed}')" = 1 ] && break
      sleep 1
    done
    mapfile -t pods < <(kubectl -n "$NS" get pods -l "app.kubernetes.io/name=$name" -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}')
    first=$(evict "${pods[0]}")
    second=$(evict "${pods[1]}")
    echo "first eviction: $first"
    echo "second eviction: $second"
    grep -q '"status":"Success"' <<<"$first" || { echo "the first eviction should be allowed"; exit 1; }
    grep -q "disruption budget" <<<"$second" || { echo "the second eviction should be refused"; exit 1; }
    kubectl -n "$NS" rollout status "deployment/$name" --timeout=120s
    outcome="first eviction allowed, second refused"
  fi
  rows+="| \`$tier\` | $ready | $found | $outcome |"$'\n'
done

{
  echo "### Generated services on kind"
  echo
  echo "| Tier | Ready pods | Fixable HIGH/CRITICAL | Disruption budget |"
  echo "|---|---|---|---|"
  echo "$rows"
  echo "The plain \`python:3.13-slim\` base image had **$base** fixable HIGH/CRITICAL findings in the same scan."
} >>"$SUMMARY"
