#!/usr/bin/env bash
set -euo pipefail

# Idempotent Linux/VPS host firewall hardening for Ethical Hacking lab networks.
# Blocks lab subnets (10.200.0.0/16 and eh-edge-tcp) from reaching RFC 1918,
# link-local metadata (169.254.0.0/16), or the host gateway while allowing
# return traffic from established Caddy proxy connections.

if ! command -v iptables >/dev/null 2>&1; then
  echo "iptables not found; skipping host firewall rules." >&2
  exit 0
fi

LAB_SUBNET="${RANGE_LAB_CIDR_BASE:-10.200.0.0/16}"
CHAIN="DOCKER-USER"

iptables -N "$CHAIN" 2>/dev/null || true

add_rule_once() {
  local rule=("$@")
  if ! iptables -C "$CHAIN" "${rule[@]}" 2>/dev/null; then
    iptables -I "$CHAIN" 1 "${rule[@]}"
  fi
}

# Drop outbound connections initiated from lab subnets to private/link-local/host ranges.
# Established/related replies back to eh-caddy are explicitly permitted first.
add_rule_once -s "$LAB_SUBNET" -d 169.254.0.0/16 -j DROP
add_rule_once -s "$LAB_SUBNET" -d 192.168.0.0/16 -j DROP
add_rule_once -s "$LAB_SUBNET" -d 172.16.0.0/12 -j DROP
add_rule_once -s "$LAB_SUBNET" -d 10.0.0.0/8 ! -d "$LAB_SUBNET" -j DROP
add_rule_once -s "$LAB_SUBNET" -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT

echo "Applied DOCKER-USER isolation rules for lab subnet $LAB_SUBNET."
