#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

SKIP_K3S=0
SKIP_BUILD=0
for arg in "$@"; do
  case "$arg" in
    --skip-k3s) SKIP_K3S=1 ;;
    --skip-build) SKIP_BUILD=1 ;;
  esac
done

echo "=== Ethical Hacking Range — Linux / macOS / WSL2 Setup ==="

if [[ ! -f .env && -f .env.example ]]; then
  cp .env.example .env
  echo "Created .env from .env.example"
fi

docker info >/dev/null

if [[ "$SKIP_BUILD" -eq 0 ]]; then
  echo "Building local shared & challenge images..."
  docker build -t eh-flag-init:local content/_shared-services/flag-init
  docker build -t eh-mock-imds:local content/_shared-services/mock-imds
  docker build -t eh-chal-header-proxy-bypass:local content/topics/01-web-http-foundations/challenges/header-proxy-bypass
  docker build -t eh-chal-proxy-cache-deception-origin:local content/topics/01-web-http-foundations/challenges/proxy-cache-deception/origin
  docker build -t eh-chal-proxy-cache-deception-bot:local content/topics/01-web-http-foundations/challenges/proxy-cache-deception/bot
  docker build -t eh-chal-proxy-cache-deception-cache:local content/topics/01-web-http-foundations/challenges/proxy-cache-deception/cache
  docker build -t eh-chal-jwt-kid-bola:local content/topics/02-web-auth-access-control/challenges/jwt-kid-bola
  docker build -t eh-chal-mass-assignment-role-chain:local content/topics/02-web-auth-access-control/challenges/mass-assignment-role-chain
  docker build -t eh-chal-oauth-jwks-race-idp:local content/topics/02-web-auth-access-control/challenges/oauth-jwks-race/idp
  docker build -t eh-chal-oauth-jwks-race-vault:local content/topics/02-web-auth-access-control/challenges/oauth-jwks-race/vault
  docker build -t eh-chal-oauth-jwks-race-web:local content/topics/02-web-auth-access-control/challenges/oauth-jwks-race/web
  docker build -t eh-chal-sqli-ledger-search:local content/topics/03-web-injection-ssrf/challenges/sqli-ledger-search
  docker build -t eh-chal-ssti-jinja-sandbox:local content/topics/03-web-injection-ssrf/challenges/ssti-jinja-sandbox
  docker build -t eh-chal-xxe-ssrf-pdf-pipeline-signer:local content/topics/03-web-injection-ssrf/challenges/xxe-ssrf-pdf-pipeline/signer
  docker build -t eh-chal-xxe-ssrf-pdf-pipeline-portal:local content/topics/03-web-injection-ssrf/challenges/xxe-ssrf-pdf-pipeline/portal
  docker build -t eh-chal-ssrf-imds-loot-web:local content/topics/04-cloud-web-iam-imds-storage/challenges/ssrf-imds-loot/web
  docker build -t eh-chal-ssrf-imds-loot-storage:local content/topics/04-cloud-web-iam-imds-storage/challenges/ssrf-imds-loot/storage
  docker build -t eh-chal-dmz-proxy-pivot-proxy:local content/topics/05-net-web-dns-tls-proxies-pivoting/challenges/dmz-proxy-pivot/proxy
  docker build -t eh-chal-dmz-proxy-pivot-internal:local content/topics/05-net-web-dns-tls-proxies-pivoting/challenges/dmz-proxy-pivot/internal
  docker build -t eh-chal-hop-by-hop-desync-worker:local content/topics/07-web-reasoning-and-chaining/challenges/hop-by-hop-desync-ssti/worker
  docker build -t eh-chal-hop-by-hop-desync-gateway:local content/topics/07-web-reasoning-and-chaining/challenges/hop-by-hop-desync-ssti/gateway
  docker build -t eh-chal-hop-by-hop-desync-edge:local content/topics/07-web-reasoning-and-chaining/challenges/hop-by-hop-desync-ssti/edge
  docker build -t eh-chal-blind-sqli-crypto-oracle-kms:local content/topics/07-web-reasoning-and-chaining/challenges/blind-sqli-crypto-oracle/kms
  docker build -t eh-chal-blind-sqli-crypto-oracle-portal:local content/topics/07-web-reasoning-and-chaining/challenges/blind-sqli-crypto-oracle/portal
fi

if [[ "$(uname -s)" == "Linux" ]] && [[ -x deploy/firewall/apply-lab-isolation.sh ]] && [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
  ./deploy/firewall/apply-lab-isolation.sh
fi

COMPOSE_ARGS=(-f docker-compose.yml)

if [[ "$SKIP_K3S" -eq 0 ]]; then
  if ! command -v k3d >/dev/null 2>&1; then
    echo "Installing k3d..."
    curl -fsSL https://raw.githubusercontent.com/k3d-io/k3d/main/install.sh | bash
  fi

  if ! k3d cluster list --no-headers 2>/dev/null | grep -q '^eh-range '; then
    echo "Creating local k3d cluster 'eh-range'..."
    k3d cluster create eh-range --k3s-arg "--tls-san=k3d-eh-range-server-0@server:0"
  fi

  mkdir -p deploy/k3s
  k3d kubeconfig get eh-range | sed -E 's#https://(0\.0\.0\.0|127\.0\.0\.1|host\.docker\.internal):[0-9]+#https://k3d-eh-range-server-0:6443#g' > deploy/k3s/kubeconfig.container.yaml
  COMPOSE_ARGS+=(-f docker-compose.k3s.yml)
fi

docker compose "${COMPOSE_ARGS[@]}" up -d --build

if command -v python3 >/dev/null 2>&1; then
  if [[ ! -d tooling/.venv ]]; then
    python3 -m venv tooling/.venv
  fi
  ./tooling/.venv/bin/pip install -e "./tooling[test]" --quiet
  ./tooling/.venv/bin/ehctl doctor || true
fi

echo "Setup complete! Web Portal: http://localhost:3000 | API: http://localhost:5000/scalar/v1 | TUI: ./tooling/.venv/bin/ehtui"
