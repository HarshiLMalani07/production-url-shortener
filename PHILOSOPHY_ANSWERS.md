# Philosophy Answers – URL Shortener DevOps Assessment

## 1. On Deployment Risk: Database Migrations + Code Changes

**Question**: You're about to deploy a database migration alongside a code change. What could go wrong and how do you sequence the deployment to minimize risk?

**Answer**:

Database migrations paired with code changes carry significant risk: if the migration succeeds but the new code fails, you're left with a database schema the old code can't read. Conversely, if the new code deploys first, it may try to access columns that don't yet exist.

**Risk Scenarios**:
- New code expects a column that hasn't been added → 500 errors
- Old rollback code runs against new schema → inconsistency
- Migration is irreversible and fails mid-way → partial state

**Sequencing Strategy**:
1. **Deploy backward-compatible schema first** (as a separate deployment):
   - Add new columns, mark old ones deprecated (don't remove)
   - This allows old code to still run safely
2. **Deploy new code** (via standard blue-green):
   - Code reads and writes to both old and new columns
   - Health checks verify compatibility
3. **Deploy cleanup** (later, after monitoring):
   - Remove deprecated columns in a follow-up migration
   - By now, all traffic is on new code

**Example**: Adding a `user_id` field to URL records:
```sql
-- Step 1: Add column without dropping
ALTER TABLE urls ADD COLUMN user_id UUID DEFAULT NULL;
-- Old code: ignores user_id
-- New code: populates user_id

-- Step 2: (after 24h monitoring) Remove dependency on old schema
-- Deploy code that assumes user_id is present

-- Step 3: (after another 24h) Clean up old columns if any
```

This approach means **rollback is always safe**: old code works with new schema because it only reads what it needs.

---

## 2. On Monitoring vs Observability: Green Dashboards, User Errors

**Question**: Your dashboards are green but users are reporting errors. How is this possible, and what would you build differently to catch it?

**Answer**:

Green dashboards don't mean users aren't experiencing problems. This gap exists because **monitoring answers "is the system up?" while observability answers "why is it broken?"**

**Why Dashboards Lie**:
- **Aggregation hides outliers**: 99.9% success rate means 0.1% of users hit errors
- **Passive vs active checks**: Health checks hit `/health` endpoint (artificial path), not real user flows (`POST /shorten` under load)
- **Sampling**: Prometheus scrapes every 15s; an error cascade between scrapes is invisible
- **Silent failures**: A timeout or retry loop doesn't always return HTTP 500

**Real Example**: 
- Dashboard shows request latency p95 = 200ms (green)
- In reality, 0.5% of requests time out silently, client retries, data is duplicated
- Users see duplicate shortened URLs but metrics stay green

**What Would Catch It**:
1. **Structured logging**: Log every request outcome (success/retry/timeout) with tracing IDs
   ```json
   {"timestamp": "...", "request_id": "uuid", "status": "timeout", "retry": 2, "user_id": "abc"}
   ```
   Query: `logs | filter retry > 1 | stats count by user_id`

2. **User-centric metrics**:
   - Track "successful shorten operations from user perspective" (not just HTTP 200)
   - Include client-side errors, retries, and duplicate detections

3. **Synthetic monitoring**: 
   - Periodically shorten a test URL from outside the system
   - Alert if test URL can't be immediately retrieved (catches real issues users face)

4. **Error budgets**: 
   - "We can tolerate X% error rate"
   - Alert when approaching budget, not when it's breached

5. **Distributed tracing**:
   - Follow a request through app → DB → cache
   - Identify which component is slow/failing

**The Fix**: Replace dashboard-centric thinking with **"Can an engineer debug an issue without SSH'ing in?"** If the answer is no, observability is missing.

---

## 3. On IaC Discipline: Manual SSH Changes in Production

**Question**: A colleague manually SSH'd into the production server and changed an Nginx config to fix an urgent bug. The fix worked. What's the problem, and what do you do now?

**Answer**:

The colleague bypassed the entire governance model. The problem isn't the fix—it's that:
1. **The changes aren't in version control** → no audit, no rollback
2. **The server state is now undocumented** → next Terraform apply overwrites changes
3. **No one else knows what changed** → tribal knowledge
4. **The fix can't be tested or reviewed** → risk of unintended consequences
5. **Infrastructure reproducibility is broken** → disaster recovery fails

**Immediate Actions**:
1. **Document the exact change**:
   ```bash
   ssh ubuntu@server
   diff -u <original-nginx-conf-from-repo> /etc/nginx/nginx.conf
   ```
   Capture the diff and paste into a code review.

2. **Add the fix to version control**:
   - Update `nginx/nginx.conf` in the repo with the fix
   - Create a pull request explaining why (urgent bug)
   - Get approval before merging

3. **Reapply via Terraform/infrastructure code**:
   - Once merged, revert the manual change on the server
   - Deploy the new config through the normal pipeline
   - Verify it works again (same as the manual fix)

4. **Establish a process**:
   - For urgent fixes: Deploy via CI/CD anyway (takes 5 min, not manual)
   - For actual emergencies: Manual fix is allowed but MUST be documented in Slack/ticket within 1 hour
   - Post-mortem: Why didn't the CI/CD pipeline work fast enough?

**Why This Matters**:
- On-call engineer gets paged at 3am, manually fixes it, doesn't document
- Next engineer can't reproduce the fix
- Server gets wiped and redeployed without the fix → production breaks
- Root cause: IaC wasn't trusted because it was bypassed once

**Going Forward**: 
- All configuration changes must come through version control
- Emergency fixes are allowed (document immediately) but are temporary
- "Known Gaps" section in README is better than undocumented servers

---

## 4. On DevOps Role: Developer Says "It Works On My Machine"

**Question**: A developer asks you to "just run their code"—it works on their machine. What does DevOps mean to you and where does your responsibility begin and end?

**Answer**:

DevOps isn't "run code for developers." It's **removing barriers between dev and production while maintaining reliability.**

**What DevOps Means**:
- Write code once, test it in an environment that mirrors production
- If it works in that environment, it works in production
- Failure is a system problem, not a person problem

**Where My Responsibility Begins & Ends**:

| Begins | Ends |
|--------|------|
| Ensuring the code *can* run in production (tests, builds, deploys) | Writing the application code |
| Providing reproducible environments (Docker, IaC) | Debugging app logic ("why does your algorithm fail?") |
| Raising blockers if code fails tests/scans | Rewriting code to fix business logic |
| Documenting deployment steps | Teaching developers is secondary |

**When a Developer Says "Works On My Machine"**:

**Scenario 1: It's their fault**
```
Developer: "I hardcoded the DB password in my code. Works on my laptop."
DevOps: "That's a security issue and breaks in CI/CD. Fix it."
→ My responsibility: Enforce secrets via environment vars
→ Their responsibility: Use environment vars
```

**Scenario 2: It's the environment**
```
Developer: "My app needs Python 3.12, but production has 3.11."
DevOps: "We need to update or you need to support 3.11."
→ My responsibility: Ensure code runs in the standard image
→ Their responsibility: Don't rely on bleeding-edge versions
```

**Scenario 3: It's my fault**
```
Developer: "The tests pass locally but fail in CI."
(CI has different network, different packages, different order of operations)
DevOps: "That's my mistake—CI environment should match local exactly."
→ My responsibility: Fix CI environment
→ Their responsibility: Tests must be deterministic
```

**My Boundary**:

I stop when code enters production. If it fails there:
1. **I investigate**: Is it infra? Is it environment?
2. **I report**: "Logs show thread pool exhaustion due to high request volume"
3. **I protect**: I don't let broken code cascade further
4. **Developer owns**: Fixing the business logic

**The Real Win**:
If a developer can run `make deploy` and see their code in production in 30 seconds with confidence it will work, I've done my job. The developer doesn't need to know Terraform or Nginx. They just need to write testable code.

---

## Summary

These questions test whether I think in **systems**, not just **tools**. Deployment, observability, infrastructure-as-code, and role clarity all reflect maturity in how I approach production systems.
