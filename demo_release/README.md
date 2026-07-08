# ERPNext Policy Calculator Demo Package

This package contains a portable ERPNext demo dataset for the Novastent-DES distributor policy calculator scenario.

## What Is Included

- ERPNext/Frappe site database backup:
  - `backups/erpnext-demo-2026-07-08-database.sql.gz`
- ERPNext public/private file backups:
  - `backups/erpnext-demo-2026-07-08-files.tar`
  - `backups/erpnext-demo-2026-07-08-private-files.tar`
- Restore helper:
  - `scripts/restore-demo.sh`
- Seed/API code in the ERPNext app:
  - `erpnext.utilities.policy_calculator_demo`

The backup contains demo-only data. Do not include `site_config_backup.json` in a public release because it can contain database credentials.

## Demo Data Summary

Policy:

- Policy code: `PRMF-2025-0115-0088`
- Policy name: `2025年心脏介入产品组 Novastent-DES 促销政策`
- Policy type: `BUY_GIFT`
- Product: `HW-NOVASTENT-DES`
- Dealer: `HW-DEALER-CD-BOMAI` / `成都博迈医疗器械有限公司`

Quarterly input data:

| Quarter | Target Implants | Actual Implants | Unit Price | PIS Purchase Rate | PIS Implant Rate |
|---|---:|---:|---:|---:|---:|
| Q1 | 80 | 92 | 2800 | 108% | 105% |
| Q2 | 120 | 108 | 2800 | 102% | 101% |
| Q3 | 120 | 151 | 2800 | 112% | 108% |
| Q4 | 120 | 154 | 2800 | 115% | 110% |

Generated ERPNext records:

- `Sales Invoice`: `HW-POLICY-SINV-Q1-2025`
- `Sales Invoice`: `HW-POLICY-SINV-Q2-2025`
- `Sales Invoice`: `HW-POLICY-SINV-Q3-2025`
- `Sales Invoice`: `HW-POLICY-SINV-Q4-2025`
- `Promotional Scheme`: `PRMF-2025-0115-0088`
- `Customer`: `HW-DEALER-CD-BOMAI`
- `Item`: `HW-NOVASTENT-DES`

## Restore Into a Local Docker Demo

Prerequisites:

- Docker Desktop is running.
- The ERPNext Docker demo stack is running.
- Backend container name: `frappe_docker_erpnext_demo-backend-1`
- Site name: `frontend`

From the repository root:

```bash
bash demo_release/scripts/restore-demo.sh
```

The restore script copies the backup files into the backend container and runs `bench restore`.

Default login after restore:

- URL: `http://localhost:8080`
- User: `Administrator`
- Password: `admin`

Open the demo record:

```text
http://localhost:8080/desk/sales-invoice/HW-POLICY-SINV-Q1-2025
```

Open the list:

```text
http://localhost:8080/desk/sales-invoice
```

## Re-Seed Without Restoring The Full Backup

If the ERPNext app code is already present in the container, run:

```bash
docker exec frappe_docker_erpnext_demo-backend-1 \
  bench --site frontend execute erpnext.utilities.policy_calculator_demo.seed_demo_data
```

This creates or updates the policy demo records idempotently.

## REST API Connection

ERPNext exposes whitelisted Python methods through:

```text
POST /api/method/<dotted.python.method>
GET  /api/method/<dotted.python.method>
```

Base URL for the local demo:

```text
http://localhost:8080
```

### Authentication

For browser/manual testing, log in as `Administrator`.

For an external agent, use API key authentication:

```http
Authorization: token <api_key>:<api_secret>
Content-Type: application/json
```

Create an API key in ERPNext:

1. Open `http://localhost:8080/app/user/Administrator`.
2. Generate API Key and API Secret.
3. Store them in the external agent's secret manager.

Do not hard-code API secrets in prompts or source code.

### Health Check

```bash
curl -sS http://localhost:8080/api/method/ping
```

Expected response:

```json
{"message":"pong"}
```

### Get Policy Demo Payload

Returns policy parameters, quarterly inputs, calculated quarterly rewards, and annual trace-up summary.

```bash
curl -sS \
  "http://localhost:8080/api/method/erpnext.utilities.policy_calculator_demo.get_policy_demo_payload?policy_code=PRMF-2025-0115-0088" \
  -H "Authorization: token <api_key>:<api_secret>"
```

### Calculate Policy Reward

Standard calculation:

```bash
curl -sS \
  "http://localhost:8080/api/method/erpnext.utilities.policy_calculator_demo.calculate_policy_reward?policy_code=PRMF-2025-0115-0088" \
  -H "Authorization: token <api_key>:<api_secret>"
```

Force annual trace-up calculation:

```bash
curl -sS \
  "http://localhost:8080/api/method/erpnext.utilities.policy_calculator_demo.calculate_policy_reward?policy_code=PRMF-2025-0115-0088&force_annual_trace=1" \
  -H "Authorization: token <api_key>:<api_secret>"
```

### Query Records Through ERPNext Resource API

List the four policy sales invoices:

```bash
curl -sS \
  'http://localhost:8080/api/resource/Sales%20Invoice?fields=["name","policy_period","policy_target_implants","policy_actual_implants","policy_unit_price","policy_pis_purchase_rate","policy_pis_implant_rate","policy_reward_amount","policy_gift_qty"]&filters=[["Sales Invoice","policy_code","=","PRMF-2025-0115-0088"]]' \
  -H "Authorization: token <api_key>:<api_secret>"
```

Fetch one invoice:

```bash
curl -sS \
  "http://localhost:8080/api/resource/Sales%20Invoice/HW-POLICY-SINV-Q1-2025" \
  -H "Authorization: token <api_key>:<api_secret>"
```

## External Agent Suggested Prompt

Use this as the system or tool instruction for an external intelligent query agent:

```text
You can query ERPNext at http://localhost:8080.
Use API token authentication with the Authorization header.
For the Novastent-DES policy demo, call:
- erpnext.utilities.policy_calculator_demo.get_policy_demo_payload
- erpnext.utilities.policy_calculator_demo.calculate_policy_reward
For source records, query Sales Invoice where policy_code = PRMF-2025-0115-0088.
Always cite the ERPNext record names used in your answer.
```

## GitHub Release Upload

Recommended Release tag:

```text
erpnext-policy-demo-2026-07-08
```

Upload these assets to the Release:

- `demo_release/backups/erpnext-demo-2026-07-08-database.sql.gz`
- `demo_release/backups/erpnext-demo-2026-07-08-files.tar`
- `demo_release/backups/erpnext-demo-2026-07-08-private-files.tar`
- `demo_release/erpnext-policy-demo-2026-07-08.tar.gz`

Do not upload:

- `site_config.json`
- `site_config_backup.json`
- `.env`
- API secrets
- Docker volume directories
- `node_modules`
