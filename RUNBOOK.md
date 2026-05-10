# URL Shortener Operations Runbook

## 1. Check System Health

```bash
ssh ubuntu@<SERVER_IP>
make status
make health
```

Expected: all containers healthy, active slot visible, health check passes.

## 2. Deploy New Version

```bash
# Preferred: push to main and let GitHub Actions deploy
git push origin main

# Manual fallback
ssh ubuntu@<SERVER_IP>
make deploy
```

Deployment is blue/green. The inactive slot is updated first, health-checked, then Nginx is reloaded to switch traffic.

## 3. Roll Back

```bash
ssh ubuntu@<SERVER_IP>
make rollback
```

Use this if the new release passes deploy checks but users still report issues.

## 4. Investigate 5xx Errors

Alert condition: 5xx rate above 5% for 2 minutes.

```bash
ssh ubuntu@<SERVER_IP>
make logs
make nginx-rate
docker compose logs postgres
docker compose logs redis
```

If the issue persists, roll back first, then inspect logs and the last deploy.

## 5. Access Monitoring

Prometheus, Grafana, and Alertmanager are bound to localhost on the VM.

```bash
ssh -L 9090:localhost:9090 ubuntu@<SERVER_IP>
ssh -L 3000:localhost:3000 ubuntu@<SERVER_IP>
ssh -L 9093:localhost:9093 ubuntu@<SERVER_IP>
```

- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000
- Alertmanager: http://localhost:9093

## 6. SSL Notes

The deployment currently uses a self-signed certificate because public DNS delegation is still pending. Once DNS is delegated, it will be replaced with a Let’s Encrypt certificate and keep the same Nginx layout.

## Common Commands

| Command | Effect |
|---------|--------|
| `make deploy` | Deploy to inactive slot, then switch traffic |
| `make rollback` | Switch back to the previous slot |
| `make status` | Show the active slot and running containers |
| `make logs` | Tail application and Nginx logs |
| `make health` | Run the live health check |
| `make nginx-rate` | Report the Nginx 5xx rate |

