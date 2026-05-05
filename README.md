# URL Shortener DevOps Assessment

![CI/CD](https://github.com/your-org/url-shortener-devops/actions/workflows/ci-cd.yml/badge.svg)

A production-grade URL shortening service with zero-downtime deployment, automated monitoring, and infrastructure-as-code.

## Architecture

```
                                  ┌─────────────┐
                                  │   Clients   │
                                  └──────┬──────┘
                                         │ HTTPS
                                  ┌──────▼──────┐
                                  │   Nginx     │ (SSL, Rate Limit)
                                  │   (Port     │
                                  │   443)      │
                   ┌──────────────┴─────┬────┘
                   │                    │
            ┌──────▼─────────┐   ┌──────▼─────────┐
            │   app_blue     │   │   app_green    │
            │   (Port 8000)  │   │   (Port 8000)  │
            │   VER N        │   │   VER N+1      │
            └──────┬─────────┘   └──────┬─────────┘
                   │                    │
                   └──────────┬─────────┘
                              │
                    ┌─────────▼──────────┐
                    │  PostgreSQL + Redis│
                    │  (Private Network) │
                    └────────────────────┘

Monitoring Stack:
├─ Prometheus (port 9090) - Collects metrics from app & node_exporter
├─ Grafana (port 3000) - Dashboards and alerting
└─ Node Exporter - System metrics
```

## Features

- **FastAPI Application**: POST /shorten, GET /{code}, GET /health, GET /metrics
- **Blue-Green Deployment**: Zero-downtime deployments with automatic rollback
- **Infrastructure-as-Code**: Terraform for AWS, no manual console work
- **CI/CD Pipeline**: GitHub Actions with tests → build → push → deploy
- **Security Hardening**: SSH key-only auth, firewall at cloud and OS level
- **Observability**: Prometheus + Grafana with alerting
- **Operations Automation**: Makefile for deploy, rollback, status, health

## Prerequisites

- AWS Account with Free Tier or compute credits
- Pre-created EC2 SSH key pair
- GitHub personal access token (for image registry and CI/CD)
- Domain name configured in Route53 or available for DNS setup
- Local Docker and Docker Compose for development
- Populate environment variables via `.env` (see `.env.example`)

## Quick Start

### Local Development

```bash
# Create env file
cp .env.example .env
# Edit .env with your values

# Build and start services
docker compose up -d

# View logs
docker compose logs -f app_blue

# Shorten a URL
curl -X POST http://localhost:8000/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.example.com/very/long/url"}'

# Access short URL
curl -L http://localhost/<code>
```

### Production Deployment

1. **Prepare AWS Infrastructure**
   ```bash
   cd terraform
   cp terraform.tfvars.example terraform.auto.tfvars
   # Edit terraform.auto.tfvars with your values (especially ssh_allowed_cidr)
   AWS_PROFILE=habeeb terraform init
   terraform plan
   terraform apply
   ```

   The backend state bucket is bootstrapped from `terraform/bootstrap` using the `habeeb` AWS profile before the root module is initialized.

2. **Configure Secrets in GitHub**
   ```
   Settings → Secrets and variables → Actions → New repository secret
   - SSH_PRIVATE_KEY: Private key for EC2 SSH
   - SERVER_IP: EC2 public IP
   - SERVER_USER: ubuntu
   - REGISTRY_TOKEN: GitHub token for image registry
   - REGISTRY_USER: GitHub username
   ```

3. **Set Up Let's Encrypt on Server**
   ```bash
   ssh -i /path/to/key.pem ubuntu@<server-ip>
   docker run -it --rm \
     -v /etc/letsencrypt:/etc/letsencrypt \
     -p 80:80 -p 443:443 \
     certbot/certbot certonly \
       --standalone \
       -d urlshortener-app.com
   ```

4. **Deploy Application**
   Push code to main branch to trigger CI/CD pipeline.

## Operations

All operations use the Makefile:

```bash
make build       # Build application image
make up          # Start all services
make down        # Stop all services
make deploy      # Deploy to inactive slot (PRODUCTION ONLY)
make rollback    # Rollback to previous slot
make status      # Show deployment status
make logs        # Tail logs
make health      # Run health check
make nginx-rate  # Show Nginx 5xx rate
make backup      # Run PostgreSQL backup
make clean       # Clean up containers
```

## Monitoring

- **Prometheus**: http://localhost:9090 (bound to 127.0.0.1)
- **Grafana**: http://localhost:3000 (bound to 127.0.0.1; password via `GRAFANA_PASSWORD`)
- **Alertmanager**: http://localhost:9093 (bound to 127.0.0.1)
- **Alerts**: Alertmanager via SMTP (configure in `.env`)

Key metrics tracked:
- Request rate (requests/sec)
- Error rate (5xx %)
- Request latency (95th percentile)
- App uptime
- Database/Redis health

## Security

- **Network**: Only ports 22 (SSH), 80 (HTTP), 443 (HTTPS) open
- **SSH**: Key-based auth only, password auth disabled, root login disabled
- **Secrets**: All credentials passed as environment variables, never in code/image
- **Containers**: All running as non-root user (appuser)
- **Image Scanning**: Trivy scans on every build
- **Firewall**: OS-level ufw + AWS security groups

## Architecture Decisions

### Blue-Green Deployment
Why: Zero-downtime deployments, instant rollback capability, traffic switch via Nginx reload.

### Docker Compose on Single Instance
Why: Simplicity, sufficient for assessment workload, Docker Compose is familiar to most DevOps engineers.

### Nginx Reverse Proxy
Why: SSL termination, security headers, rate limiting, request routing, logging.

### Prometheus + Grafana
Why: Standard monitoring stack, easy alerting, visual dashboards, Prometheus-format metrics.

### Terraform
Why: Infrastructure as code, cloud-agnostic templates, state management, repeatability.

## Known Limitations & Gaps

1. **TLS Certificate**: Self-signed or Let's Encrypt with manual setup required initially
2. **Scaling**: Single instance only; would need load balancer for HA
3. **Database Backups**: Script provided; schedule via cron for daily runs
4. **Nginx Logs**: Parsed by `scripts/nginx-5xx-rate.sh`; cron scheduling still required
5. **Secrets Management**: Using GitHub Secrets; would use AWS Secrets Manager in production
6. **Alert Routing**: Alertmanager requires SMTP credentials in `.env`
7. **Metrics Retention**: 7 days; adjust `--storage.tsdb.retention.time` in Prometheus

## Testing

```bash
uv run pytest app/test_main.py -v
```

Tests cover:
- Shorten endpoint (valid and invalid URLs)
- Redirect endpoint (found and not found)
- Health endpoint
- Metrics endpoint

## Troubleshooting

**App not accessible**: Check Nginx logs - `docker compose logs nginx`
**High error rate**: Check app logs - `make logs`
**Deployment failed**: Run `make rollback` to switch back to previous version
**Health check failing**: Verify PostgreSQL/Redis are healthy - `make status`

## File Structure

```
.
├── app/                          # FastAPI application
│   ├── main.py                   # Application code
│   ├── test_main.py              # Unit tests
│   ├── requirements.txt           # Python dependencies
│   ├── Dockerfile                # Multi-stage build
│   └── .dockerignore
├── nginx/                         # Nginx configuration
│   ├── nginx.conf                # Reverse proxy + security
│   └── Dockerfile
├── terraform/                     # Infrastructure as Code
│   ├── provider.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── networking.tf
│   ├── compute.tf
│   ├── firewall.tf
│   ├── bootstrap/
│   └── cloud-init.sh
├── prometheus/                    # Monitoring configuration
│   ├── prometheus.yml
│   └── alert_rules.yml
├── grafana/                       # Dashboard provisioning
│   └── provisioning/
├── alertmanager/                  # Alertmanager config
│   └── alertmanager.yml
├── scripts/                       # Ops scripts
│   ├── deploy.sh                 # Blue-green deployment
│   ├── alert-5xx.sh              # Email alert handler
│   ├── nginx-5xx-rate.sh          # Nginx log parser
│   └── backup-postgres.sh         # PostgreSQL backup script
├── .github/workflows/             # CI/CD pipeline
│   └── ci-cd.yml
├── docker-compose.yml            # Local and prod orchestration
├── .env.example                  # Environment variable template
├── Makefile                      # Ops commands
└── README.md                     # This file
```

## Cleanup

After assessment submission:

```bash
cd terraform
terraform destroy
```

This removes all AWS resources created.

## Performance Notes

- App startup: ~2-3 seconds
- Image build: ~1-2 minutes
- Deployment: ~30-45 seconds (health check + Nginx reload)
- Health check interval: 30 seconds
- Metrics scrape: 15 seconds

## CI/CD Pipeline

GitHub Actions workflow:
1. **Lint**: ruff code quality checks
2. **Test**: pytest
3. **Build**: Docker multi-stage build to ghcr.io
4. **Scan**: Trivy vulnerability scan
5. **Deploy**: SSH to server, pull image, deploy to inactive slot

Pipeline blocks deployment if:
- Linting fails
- Tests fail
- Image scan finds critical vulnerabilities

## Support & Questions

For assessment-specific questions, refer to:
- FastAPI docs: https://fastapi.tiangolo.com/
- Terraform AWS provider: https://registry.terraform.io/providers/hashicorp/aws/latest/docs
- Docker: https://docs.docker.com/
- Prometheus: https://prometheus.io/docs/
- Nginx: https://nginx.org/en/docs/
