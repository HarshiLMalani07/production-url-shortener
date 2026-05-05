.PHONY: help deploy rollback status logs health build up down clean test uv-sync

help:
	@echo "URL Shortener DevOps - Operations Commands"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@echo "Targets:"
	@echo "  build       Build application image"
	@echo "  up          Start all services"
	@echo "  down        Stop all services"
	@echo "  deploy      Deploy latest image to inactive slot"
	@echo "  rollback    Rollback to previous slot"
	@echo "  status      Show deployment status"
	@echo "  logs        Tail application and Nginx logs"
	@echo "  health      Run health check"
	@echo "  nginx-rate  Show Nginx 5xx rate"
	@echo "  backup      Run PostgreSQL backup"
	@echo "  clean       Remove all containers and volumes"

build:
	@echo "Building application image..."
	docker compose build app_blue

uv-sync:
	@echo "Syncing Python dependencies with uv..."
	uv sync --frozen --all-extras

test: uv-sync
	@echo "Running tests with uv..."
	uv run pytest app/test_main.py -v

up:
	@echo "Starting all services..."
	docker compose up -d
	@sleep 3
	$(MAKE) status

down:
	@echo "Stopping all services..."
	docker compose down

deploy:
	@bash scripts/deploy.sh deploy

rollback:
	@bash scripts/deploy.sh rollback

status:
	@bash scripts/deploy.sh status

logs:
	@bash scripts/deploy.sh logs

health:
	@bash scripts/deploy.sh health

nginx-rate:
	@docker compose exec -T nginx /app/scripts/nginx-5xx-rate.sh /var/log/nginx/access.log

backup:
	@bash scripts/backup-postgres.sh

clean:
	@echo "Cleaning up containers and volumes..."
	docker compose down -v
	rm -f /tmp/active_slot
	@echo "Cleanup complete"
