#!/bin/bash
set -e

ACTIVE_SLOT_FILE="/tmp/active_slot"
ACTIVE_SLOT_INCLUDE="nginx/active_slot.conf"
BLUE="blue"
GREEN="green"

# Determine current active slot
get_active_slot() {
    if [ ! -f "$ACTIVE_SLOT_FILE" ]; then
        echo "$BLUE"
    else
        cat "$ACTIVE_SLOT_FILE"
    fi
}

# Get inactive slot
get_inactive_slot() {
    local active=$(get_active_slot)
    if [ "$active" = "$BLUE" ]; then
        echo "$GREEN"
    else
        echo "$BLUE"
    fi
}

# Deploy to inactive slot
deploy() {
    local inactive=$(get_inactive_slot)
    local active=$(get_active_slot)

    echo "Current active slot: $active"
    echo "Deploying to inactive slot: $inactive"

    # Pull latest image from registry
    docker compose pull app_$inactive

    # Stop the inactive slot if running
    docker compose stop app_$inactive || true
    docker compose rm -f app_$inactive || true

    # Start the new container on inactive slot
    docker compose up -d --no-deps app_$inactive

    # Wait for container to be healthy
    echo "Waiting for $inactive slot to be healthy..."
    local retries=0
    while [ $retries -lt 30 ]; do
        if docker compose exec -T app_$inactive python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health').read()" > /dev/null 2>&1; then
            echo "$inactive slot is healthy"
            break
        fi
        echo "Waiting... (attempt $((retries + 1))/30)"
        sleep 2
        ((retries++))
    done

    if [ $retries -eq 30 ]; then
        echo "ERROR: $inactive slot did not become healthy"
        exit 1
    fi

    # Switch traffic to inactive slot
    echo "Switching traffic to $inactive..."
    echo "$inactive" > "$ACTIVE_SLOT_FILE"
    if [ "$inactive" = "$BLUE" ]; then
        echo 'set $active_upstream http://app_blue:8000;' > "$ACTIVE_SLOT_INCLUDE"
    else
        echo 'set $active_upstream http://app_green:8000;' > "$ACTIVE_SLOT_INCLUDE"
    fi
    docker compose exec -T nginx nginx -s reload

    echo "Deployment complete. Active slot: $(get_active_slot)"
}

# Rollback to previous slot
rollback() {
    local current=$(get_active_slot)
    local previous=$(get_inactive_slot)

    echo "Rolling back from $current to $previous"
    echo "$previous" > "$ACTIVE_SLOT_FILE"
    if [ "$previous" = "$BLUE" ]; then
        echo 'set $active_upstream http://app_blue:8000;' > "$ACTIVE_SLOT_INCLUDE"
    else
        echo 'set $active_upstream http://app_green:8000;' > "$ACTIVE_SLOT_INCLUDE"
    fi
    docker compose exec -T nginx nginx -s reload

    echo "Rollback complete. Active slot: $(get_active_slot)"
}

# Show status
status() {
    local active=$(get_active_slot)
    echo ""
    echo "=== Deployment Status ==="
    echo "Active Slot: $active"
    echo ""
    echo "Running Containers:"
    docker compose ps
    echo ""
    echo "Last Deploy Time:"
    stat -c %y "$ACTIVE_SLOT_FILE" 2>/dev/null || echo "Never deployed"
    echo ""
}

# Tail logs
logs() {
    local active=$(get_active_slot)
    echo "Tailing logs from active slot ($active) and Nginx..."
    docker compose logs -f app_$active nginx
}

# Health check
health() {
    local active=$(get_active_slot)
    echo "Running health check on active slot ($active)..."

    if docker compose exec -T app_$active python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health').read()"; then
        echo "✓ Health check passed"
        return 0
    else
        echo "✗ Health check failed"
        return 1
    fi
}

# Print usage
usage() {
    cat <<EOF
Usage: $0 <command>

Commands:
  deploy       Deploy latest image to inactive slot and switch traffic
  rollback     Rollback to previous slot
  status       Show deployment status
  logs         Tail application and Nginx logs
  health       Run health check on active slot

Examples:
  $0 deploy
  $0 rollback
  $0 status
EOF
    exit 1
}

# Main
if [ $# -eq 0 ]; then
    usage
fi

case "$1" in
    deploy)
        deploy
        ;;
    rollback)
        rollback
        ;;
    status)
        status
        ;;
    logs)
        logs
        ;;
    health)
        health
        ;;
    *)
        echo "Unknown command: $1"
        usage
        ;;
esac
