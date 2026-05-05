# URL Shortener Operations Runbook

**Audience**: On-call DevOps engineers  
**Version**: 1.0  
**Last Updated**: 2026-05-04

## 1. Check System Health

```bash
ssh ubuntu@<SERVER_IP>
make status
make health
```

**Expected Output**: All containers running, active slot shown, health check passes.

**If Unhealthy**: Proceed to troubleshooting.

---

## 2. Deploy New Version

```bash
# Automatic via GitHub Actions (recommended)
git push origin main

# Manual deployment (if needed)
ssh ubuntu@<SERVER_IP>
make deploy
```

**Process**:
1. Code pushed to main branch
2. CI/CD pipeline runs: lint → test → build → push → deploy
3. Deploy script:
   - Pulls latest image
   - Starts container on inactive slot
   - Waits for health check (30s timeout)
   - Switches Nginx traffic via reload (no restart)
   - Previous slot kept as fallback

**Duration**: ~30-45 seconds  
**Downtime**: None (traffic switches after health check)

---

## 3. Quick Rollback (Emergency)

```bash
ssh ubuntu@<SERVER_IP>
make rollback
```

**Process**: Switches traffic back to previous slot in seconds  
**Reason**: Use after deployment if users report errors not caught by health check

---

## 4. 5xx Error Alert Response

**Alert Trigger**: >5% of requests return 5xx for 2+ minutes

**Investigation**:

```bash
ssh ubuntu@<SERVER_IP>

# Check active application logs
make logs

# Check if database is healthy
docker compose exec app_blue nc -zv postgres 5432
docker compose exec app_blue nc -zv redis 6379

# Check Nginx error log
docker compose exec nginx tail -f /var/log/nginx/error.log

# Check Nginx 5xx rate from logs
make nginx-rate

# Check resource usage
docker stats
```

**Common Causes**:
- Database connection timeout → Restart PostgreSQL: `docker compose restart postgres`
- Memory high → Increase instance size in Terraform
- Deployment in progress → Wait or rollback: `make rollback`
- Code bug → Fix code and redeploy

**Incident Response Steps**:
1. **Immediate**: Run `make rollback` if error rate persists
2. **Triage**: Check logs for error messages
3. **Root Cause**: Determine if database, cache, or app code
4. **Fix**: Either restart service or rollback
5. **Post-Mortem**: Review logs, update alerting threshold if false positive

---

## 5. Check Deployment Status

```bash
make status
```

**Output**:
```
=== Deployment Status ===
Active Slot: blue
Containers:
  app_blue:     running (deployed 2 hours ago)
  app_green:    exited  (previous deploy)
Last Deploy Time: 2026-05-04 14:23:15
```

---

## 6. View Logs

**Application Logs** (active slot):
```bash
make logs
```

**Nginx Error Logs**:
```bash
docker compose logs nginx | grep error
```

**Specific Service**:
```bash
docker compose logs -f <service_name>
docker compose logs postgres
docker compose logs redis
```

---

## 7. Manual Service Restart

```bash
# Restart specific service
docker compose restart <service>

# Example: Database
docker compose restart postgres

# Restart all
make down && make up
```

**Note**: Restarting app containers triggers redeployment (affects active slot).  
**Safer**: Use `make rollback` + redeploy.

---

## 8. Monitoring Dashboard

**Grafana**: http://localhost:3000 (via SSH tunnel)  
**Prometheus**: http://localhost:9090 (via SSH tunnel)

**Key Metrics to Watch**:
- Request Rate (requests/sec)
- Error Rate (5xx %)
- Latency (p95)
- App Uptime
- Database/Redis Health

---

## 9. SSL Certificate Renewal

```bash
ssh ubuntu@<SERVER_IP>

# Manual renewal (if Let's Encrypt)
docker run -it --rm \
  -v /etc/letsencrypt:/etc/letsencrypt \
  -p 80:80 -p 443:443 \
  certbot/certbot renew
```

---

## 10. Database Backups

```bash
# Run a one-off backup
make backup

# Schedule daily (example: 2am)
0 2 * * * cd /home/ubuntu/app && make backup >> /var/log/url-shortener-backup.log 2>&1
```

---

## 10. Scaling & Performance

**Current Capacity**: t2.micro, ~100 req/s sustained  
**Bottleneck**: Single instance, database CPU

**To Scale**:
1. Modify `instance_type` in `terraform/terraform.auto.tfvars` (→ t2.small)
2. Run `terraform plan` and `terraform apply`
3. Redeploy application

---

## Common Commands Reference

| Command | Effect |
|---------|--------|
| `make deploy` | Deploy to inactive slot, switch traffic |
| `make rollback` | Switch back to previous slot |
| `make status` | Show running containers and active slot |
| `make logs` | Tail app and Nginx logs |
| `make health` | Run HTTP health check |
| `make up` | Start all services |
| `make down` | Stop all services |

---

## Escalation Path

1. **Tier 1**: Check `make status` and logs
2. **Tier 2**: Run `make rollback`
3. **Tier 3**: Restart service (`docker compose restart postgres`)
4. **Tier 4**: Contact platform engineer (Terraform + AWS)

---

## Contact

- **On-Call**: Check roster
- **Escalation**: platform-team@company.com
- **Slack**: #operations-alerts
