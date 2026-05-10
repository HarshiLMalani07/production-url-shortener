# Philosophy Answers – URL Shortener DevOps Assessment

## 1. On Deployment Risk – Why I Built Blue-Green Deployment

When I started this project, I thought about what could go wrong: code changes + database changes at the same time = chaos. I've seen it in theory—systems break, rollback fails, users suffer. So I didn't want to just deploy and hope. That's why I built blue-green slots.

Here's what I did: I keep two running versions of the app (app_blue, app_green). When I deploy a new version, it goes to the inactive slot. I run health checks to make sure the new version actually works with the live database and Redis. Only after passing those checks does Nginx flip traffic over. If something breaks, I run `make rollback` and traffic switches back instantly—the old code is still running, still healthy. No downtime, no scrambling.

For database changes specifically, in this project the schema is simple (just URLs table), but I'd apply the same logic: add columns first (backward compatible), deploy the new code that uses those columns, then remove old columns later after a week of clean running. That way the old app version can still read the database safely if we need to rollback.

The key insight I learned: deployment isn't just "push code." It's about having a bulletproof way to undo it if reality doesn't match assumptions.

## 2. On Monitoring vs Observability – Why Dashboards Alone Aren't Enough

I set up Prometheus and Grafana because I wanted to see what's actually happening. But while building this, I realized the difference between "everything looks green" and "users are happy."

Grafana shows me pretty dashboards—request rate, latency percentiles, CPU. That's nice. But what if one user out of a thousand can't shorten URLs? The average stays green. The percentile hides it. So I added alerting: if 5% of requests return 5xx errors for 2 minutes, Alertmanager screams at me. That catches the problem *before* users complain.

If I had more time, I'd add: structured JSON logs with request IDs so I can trace a single URL through Redis, PostgreSQL, and back. Synthetic tests that run every minute, hitting `/shorten` and verifying the redirect works. That's observability—the ability to understand *any* question about the system's behavior by asking the right logs and metrics.

Right now my setup tells me the system is up. Good monitoring would tell me *why* a user's short URL didn't redirect.

## 3. On IaC Discipline – The Day I Got This Right

I've thought about this one a lot: why does it matter if someone SSHes into the server and manually edits a file?

Because tomorrow I deploy infrastructure again, and it's different from what's running. Code review doesn't catch it (never went through review). Tests don't catch it (never ran). Rollback can't fix it (not in git). Audit log is vague (just "some human clicked around").

In this project, I locked that down: everything is Terraform. VPC, security group, instance, SSH keys, cloud-init hardening—all code. When I first provisioned the server, I used cloud-init to disable password auth and harden SSH automatically. No manual SSH to run setup commands. If I had to fix something urgently, I'd do it by hand *temporarily*, take notes, then write it into Terraform and redeploy through the pipeline. Treat the manual fix as a war story, not the new standard.

The discipline saved me already: I can destroy the entire infrastructure and rebuild it in minutes. Try doing that with manual changes floating around.

## 4. On the Role of DevOps – What I Actually Do

DevOps to me isn't a job title. It's a philosophy: make it as easy and safe as possible for developers to get code to production.

I own the hard parts: the CI/CD pipeline (lint → test → build → scan → deploy), the deployment strategy (blue-green so rollback is instant), the infrastructure (VPC, security, EC2 sizing), and when things break, the observability (dashboards, alerts, logs). I also own saying "no" when something unsafe tries to ship—a Docker image with 11 HIGH vulnerabilities (which I found and documented, even though none were critical).

I don't own the application logic. I don't tell the developer how to write the `/shorten` endpoint. But I *do* own making sure when they're done writing it, they can:
- Merge code and have it tested automatically
- Watch it build, pass security scan, and deploy to production
- Flip it live with one command (`make deploy`)
- Roll it back with one command if the real-world data doesn't match assumptions
- See what's breaking via dashboards, not user complaints

If they write code that leaks secrets or doesn't scale to 1000 requests per second, that's my job to catch and send back. That's the boundary I set.

## Summary

I think about deployment as a system, not a single tool or script. Every part has to work: safe code (tests), safe containers (non-root, scanned), safe infrastructure (IaC only), safe deploy (blue-green), safe revert (instant rollback), safe observability (dashboards that tell you when something's wrong). That's what DevOps actually is.
