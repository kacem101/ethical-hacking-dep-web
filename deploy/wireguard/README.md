# Optional VPS Network-Layer Bastion (WireGuard)
For raw TCP/UDP/Nmap/Pivoting challenges hosted on a Linux VPS, run WireGuard on the VPS pointing peers at the isolated `eh-edge-tcp` / K3s lab CIDR (`10.200.0.0/16`) while keeping `apply-lab-isolation.sh` active so lab instances cannot reach the VPS host or RFC 1918 LAN.
