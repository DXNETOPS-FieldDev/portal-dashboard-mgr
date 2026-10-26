#!/usr/bin/env bash
# Deploys the NetOps Portal Dashboard Manager on a fresh RHEL-family host
# (RHEL, Rocky Linux, CentOS Stream, AlmaLinux 8/9): checks dependencies,
# lets you choose the host port, then builds and starts the container.
#
# Usage:
#   ./deploy.sh              # prompts for a port (default 5000)
#   ./deploy.sh --port 8080  # non-interactive
set -euo pipefail

DEFAULT_PORT=5000
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT=""

usage() {
  echo "Usage: $0 [--port PORT]"
  echo "  --port PORT   Host port to expose the app on (default: ${DEFAULT_PORT})"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --port)
      PORT="${2:-}"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

echo "=== NetOps Portal Dashboard Manager -- Deployment ==="
echo

# --- Step 1: Dependency checks -------------------------------------------
echo "Step 1/3: Checking dependencies..."

missing=0

if [ -r /etc/os-release ]; then
  . /etc/os-release
  echo "  Detected OS: ${PRETTY_NAME:-unknown}"
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "  MISSING: docker"
  echo "    Install:"
  echo "      sudo dnf install -y dnf-plugins-core"
  echo "      sudo dnf config-manager --add-repo https://download.docker.com/linux/rhel/docker-ce.repo"
  echo "      sudo dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin"
  echo "      sudo systemctl enable --now docker"
  missing=1
elif ! docker info >/dev/null 2>&1; then
  echo "  Docker is installed, but the daemon isn't reachable."
  echo "    Try: sudo systemctl start docker"
  echo "    If that works but you still see a permission error, add your user to the"
  echo "    docker group and log out/in: sudo usermod -aG docker \$USER"
  missing=1
else
  echo "  OK: docker"
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "  MISSING: docker compose plugin"
  echo "    Install: sudo dnf install -y docker-compose-plugin"
  missing=1
else
  echo "  OK: docker compose"
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "  MISSING: curl (used for the post-deploy health check)"
  echo "    Install: sudo dnf install -y curl"
  missing=1
else
  echo "  OK: curl"
fi

if [ "$missing" -ne 0 ]; then
  echo
  echo "Resolve the missing dependencies above, then re-run this script."
  exit 1
fi

echo
echo "Step 2/3: Choosing a port..."

if [ -z "$PORT" ]; then
  read -r -p "  Port to run the app on [${DEFAULT_PORT}]: " PORT
  PORT="${PORT:-$DEFAULT_PORT}"
fi

if ! [[ "$PORT" =~ ^[0-9]+$ ]] || [ "$PORT" -lt 1 ] || [ "$PORT" -gt 65535 ]; then
  echo "Invalid port: $PORT (must be a number between 1 and 65535)" >&2
  exit 1
fi

if command -v ss >/dev/null 2>&1 && ss -tuln 2>/dev/null | grep -q ":${PORT} "; then
  echo "  Warning: port ${PORT} already appears to be in use on this host."
  read -r -p "  Continue anyway? [y/N] " confirm
  case "$confirm" in
    y|Y) ;;
    *) echo "Aborted."; exit 1 ;;
  esac
fi

echo "  Using port ${PORT}."
echo "  Note: this only sets the host-side port. Reaching it from another"
echo "  machine may also require opening it in the host firewall, e.g.:"
echo "    sudo firewall-cmd --add-port=${PORT}/tcp --permanent && sudo firewall-cmd --reload"

echo
echo "Step 3/3: Building and starting the container..."
echo "HOST_PORT=${PORT}" > "${SCRIPT_DIR}/.env"
( cd "$SCRIPT_DIR" && docker compose up -d --build )

echo
echo "Waiting for the app to become healthy..."
healthy=0
for _ in $(seq 1 15); do
  if curl -sf "http://localhost:${PORT}/health" >/dev/null 2>&1; then
    healthy=1
    break
  fi
  sleep 1
done

echo
if [ "$healthy" -eq 1 ]; then
  echo "Deployed successfully: http://localhost:${PORT}"
else
  echo "The container started, but the health check didn't respond within 15s."
  echo "Check its logs with: docker compose logs -f"
  exit 1
fi
