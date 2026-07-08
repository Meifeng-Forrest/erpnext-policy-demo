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

## 外部软件接入指令

推荐让外部软件、智能体、BI 工具或自动化脚本通过 ERPNext REST API 读取和写入数据。不要直接连接 MariaDB/MySQL 数据库，除非只是做只读备份分析；ERPNext 的业务规则、权限、字段校验和单据状态都在应用层处理，绕过 REST API 直接写数据库容易造成单据不一致。

### 连接参数

请把以下参数配置到外部软件的连接设置或密钥管理器中：

```text
Base URL: http://localhost:8080
Auth Type: API Token
Header: Authorization: token <api_key>:<api_secret>
Content-Type: application/json
Demo Policy Code: PRMF-2025-0115-0088
Main Doctype: Sales Invoice
```

如果同事在另一台电脑访问，需要把 `localhost` 替换成运行 ERPNext 的机器 IP 或域名，例如：

```text
http://192.168.1.23:8080
```

### 连接测试

外部软件接入前先调用健康检查：

```bash
curl -sS "http://localhost:8080/api/method/ping"
```

返回下面结果表示平台可访问：

```json
{"message":"pong"}
```

再用 Token 测试读取当前登录用户：

```bash
curl -sS "http://localhost:8080/api/method/frappe.auth.get_logged_user" \
  -H "Authorization: token <api_key>:<api_secret>"
```

### 智能问数推荐接口

外部 Agent 做问数时，优先调用聚合接口，不需要自己理解所有 ERPNext 表结构：

```text
GET /api/method/erpnext.utilities.policy_calculator_demo.get_policy_demo_payload
```

参数：

```text
policy_code=PRMF-2025-0115-0088
```

示例：

```bash
curl -sS \
  "http://localhost:8080/api/method/erpnext.utilities.policy_calculator_demo.get_policy_demo_payload?policy_code=PRMF-2025-0115-0088" \
  -H "Authorization: token <api_key>:<api_secret>"
```

这个接口会返回政策、经销商、产品、季度指标、实际植入、PIS 达成率、季度奖励、年度追补等已整理好的数据，适合直接喂给外部 Agent 回答业务问题。

### 通用单据查询

如果外部软件需要直接查询 ERPNext 单据，使用 Resource API：

```text
GET /api/resource/<DocType>
GET /api/resource/<DocType>/<Document Name>
```

查询本演示政策下的四张销售发票：

```bash
curl -sS \
  'http://localhost:8080/api/resource/Sales%20Invoice?fields=["name","customer","posting_date","policy_code","policy_period","policy_target_implants","policy_actual_implants","policy_unit_price","policy_pis_purchase_rate","policy_pis_implant_rate","policy_reward_amount","policy_gift_qty"]&filters=[["Sales Invoice","policy_code","=","PRMF-2025-0115-0088"]]' \
  -H "Authorization: token <api_key>:<api_secret>"
```

读取单张发票完整内容：

```bash
curl -sS \
  "http://localhost:8080/api/resource/Sales%20Invoice/HW-POLICY-SINV-Q1-2025" \
  -H "Authorization: token <api_key>:<api_secret>"
```

### 写入或更新演示数据

外部软件如需重新生成演示数据，调用种子接口即可：

```bash
curl -sS -X POST \
  "http://localhost:8080/api/method/erpnext.utilities.policy_calculator_demo.seed_demo_data" \
  -H "Authorization: token <api_key>:<api_secret>" \
  -H "Content-Type: application/json"
```

如需更新单张销售发票上的演示字段，可使用 `PUT /api/resource/Sales Invoice/<name>`。示例：更新 Q1 实际植入数：

```bash
curl -sS -X PUT \
  "http://localhost:8080/api/resource/Sales%20Invoice/HW-POLICY-SINV-Q1-2025" \
  -H "Authorization: token <api_key>:<api_secret>" \
  -H "Content-Type: application/json" \
  --data '{"policy_actual_implants":95}'
```

更新后再调用 `calculate_policy_reward` 重新计算政策奖励。

### 外部 Agent 工具定义建议

给外部 Agent 配置工具时，至少提供这三个动作：

```text
1. ping_erpnext
   GET http://localhost:8080/api/method/ping

2. get_policy_demo_payload
   GET http://localhost:8080/api/method/erpnext.utilities.policy_calculator_demo.get_policy_demo_payload
   query: policy_code

3. calculate_policy_reward
   GET http://localhost:8080/api/method/erpnext.utilities.policy_calculator_demo.calculate_policy_reward
   query: policy_code, force_annual_trace
```

Agent 回答时应说明数据来源，例如引用 `Sales Invoice HW-POLICY-SINV-Q1-2025`、`Promotional Scheme PRMF-2025-0115-0088`，不要只给结论。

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
