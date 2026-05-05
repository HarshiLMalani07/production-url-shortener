# Philosophy Answers – URL Shortener DevOps Assessment

## 1. On Deployment Risk

Use a backward-compatible migration first, then deploy the code, then clean up later. The main failure modes are code and schema getting out of sync, partial migration failure, and unsafe rollback. I avoid that by only adding columns or tables in the first step, keeping old fields working, and only removing old schema after the new code has been running safely. That makes blue/green rollback predictable because the old release still understands the new database state.

## 2. On Monitoring vs Observability

Green dashboards can hide user pain because they summarize the system instead of showing individual request failures. I would add structured logs, request IDs, synthetic checks against the real `/shorten` flow, and tracing across app, Redis, and PostgreSQL. I would also alert on user-facing outcomes, not just on service health, so a small but real failure rate does not disappear inside averages and scrape windows.

## 3. On IaC Discipline

The problem with manual SSH changes is drift: the live server no longer matches version control. That breaks auditability, rollback, and repeatability. My response is to capture the exact diff, commit it to the repo, and redeploy it through the normal pipeline. If the fix was urgent, I would treat the manual change as temporary and make sure the permanent fix goes through code review, Terraform, or the deployment pipeline immediately after.

## 4. On the Role of DevOps

DevOps means building the path from code to production so it is reproducible, testable, and safe. My job is to provide the environment, automation, and guardrails that let developers ship with confidence. I own the build, deploy, observability, and rollback systems. I do not own application business logic, but I do own making it obvious when the code will not run, will not scale, or will not meet the platform's security and reliability standards.

## Summary

I think in systems, not isolated tools: safe deploys, useful telemetry, reproducible infrastructure, and clear boundaries between platform and application ownership.
