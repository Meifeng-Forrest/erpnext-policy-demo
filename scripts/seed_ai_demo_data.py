import calendar
from datetime import date, datetime, timedelta

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


COMPANY = "Feng.Co (Demo)"
ABBR = "FengD"
CURRENCY = "CNY"
PREFIX = "AI Demo"
TODAY = date(2026, 6, 29)


def valid_fields(doctype):
	return {df.fieldname for df in frappe.get_meta(doctype).fields} | {"name", "docstatus", "owner"}


def clean_dict(doctype, values):
	fields = valid_fields(doctype)
	return {k: v for k, v in values.items() if k in fields}


def upsert(doctype, name, values):
	values = clean_dict(doctype, values)
	values["name"] = name
	values.setdefault("owner", "Administrator")
	if frappe.db.exists(doctype, name):
		for key, value in values.items():
			if key != "name":
				frappe.db.set_value(doctype, name, key, value, update_modified=False)
		return frappe.get_doc(doctype, name)
	doc = frappe.get_doc({"doctype": doctype, **values})
	doc.db_insert()
	return doc


def reset_children(parenttype, parent, childtype):
	frappe.db.delete(childtype, {"parenttype": parenttype, "parent": parent})


def insert_child(childtype, name, parenttype, parent, parentfield, idx, values):
	values = clean_dict(childtype, values)
	values.update(
		{
			"name": name,
			"parent": parent,
			"parenttype": parenttype,
			"parentfield": parentfield,
			"idx": idx,
			"owner": "Administrator",
		}
	)
	if frappe.db.exists(childtype, name):
		frappe.delete_doc(childtype, name, force=True, ignore_permissions=True)
	frappe.get_doc({"doctype": childtype, **values}).db_insert()


def item_rate(item_code):
	return frappe.db.get_value("Item", item_code, "valuation_rate") or 0


def item_name(item_code):
	return frappe.db.get_value("Item", item_code, "item_name") or item_code


def upsert_gl_entry(name, posting_date, account, debit, credit, voucher_type, voucher_no, cost_center, **extra):
	values = {
		"posting_date": posting_date,
		"transaction_date": posting_date,
		"account": account,
		"debit": debit,
		"credit": credit,
		"debit_in_account_currency": debit,
		"credit_in_account_currency": credit,
		"account_currency": CURRENCY,
		"company": COMPANY,
		"voucher_type": voucher_type,
		"voucher_no": voucher_no,
		"against": extra.pop("against", None),
		"cost_center": cost_center,
		"is_cancelled": 0,
		"fiscal_year": str(posting_date.year),
		"transaction_currency": CURRENCY,
		"transaction_exchange_rate": 1,
		"reporting_currency_exchange_rate": 1,
		**extra,
	}
	upsert("GL Entry", name, values)


def upsert_payment_ledger_entry(
	name,
	account_type,
	account,
	party_type,
	party,
	voucher_type,
	voucher_no,
	posting_date,
	due_date,
	amount,
	cost_center,
	remarks,
):
	upsert(
		"Payment Ledger Entry",
		name,
		{
			"posting_date": posting_date,
			"company": COMPANY,
			"account_type": account_type,
			"account": account,
			"party_type": party_type,
			"party": party,
			"due_date": due_date,
			"voucher_type": voucher_type,
			"voucher_no": voucher_no,
			"against_voucher_type": voucher_type,
			"against_voucher_no": voucher_no,
			"amount": amount,
			"account_currency": CURRENCY,
			"amount_in_account_currency": amount,
			"cost_center": cost_center,
			"delinked": 0,
			"remarks": remarks,
		},
	)


def upsert_journal_entry(name, posting_date, total_debit, total_credit, remark):
	upsert(
		"Journal Entry",
		name,
		{
			"company": COMPANY,
			"voucher_type": "Journal Entry",
			"posting_date": posting_date,
			"naming_series": "ACC-JV-.YYYY.-",
			"docstatus": 1,
			"is_system_generated": 1,
			"total_debit": total_debit,
			"total_credit": total_credit,
			"difference": total_debit - total_credit,
			"total_amount": total_debit,
			"total_amount_currency": CURRENCY,
			"user_remark": remark,
			"remark": remark,
		},
	)


def insert_journal_account(parent, idx, account, debit, credit, cost_center, **extra):
	insert_child(
		"Journal Entry Account",
		f"{parent}-ACC-{idx}",
		"Journal Entry",
		parent,
		"accounts",
		idx,
		{
			"account": account,
			"account_currency": CURRENCY,
			"exchange_rate": 1,
			"debit_in_account_currency": debit,
			"debit": debit,
			"credit_in_account_currency": credit,
			"credit": credit,
			"cost_center": cost_center,
			**extra,
		},
	)


def upsert_stock_entry(name, posting_date, purpose, stock_entry_type, cost_center, **extra):
	upsert(
		"Stock Entry",
		name,
		{
			"company": COMPANY,
			"posting_date": posting_date,
			"posting_time": "09:00:00",
			"set_posting_time": 1,
			"purpose": purpose,
			"stock_entry_type": stock_entry_type,
			"docstatus": 1,
			"cost_center": cost_center,
			"remarks": extra.pop("remarks", None),
			**extra,
		},
	)


def insert_stock_entry_detail(parent, idx, item_code, qty, cost_center, s_warehouse=None, t_warehouse=None, **extra):
	rate = item_rate(item_code)
	insert_child(
		"Stock Entry Detail",
		f"{parent}-ITEM-{idx}",
		"Stock Entry",
		parent,
		"items",
		idx,
		{
			"item_code": item_code,
			"item_name": item_name(item_code),
			"s_warehouse": s_warehouse,
			"t_warehouse": t_warehouse,
			"qty": qty,
			"transfer_qty": qty,
			"uom": "Nos",
			"stock_uom": "Nos",
			"conversion_factor": 1,
			"basic_rate": rate,
			"valuation_rate": rate,
			"basic_amount": abs(qty) * rate,
			"amount": abs(qty) * rate,
			"cost_center": cost_center,
			"actual_qty": qty,
			**extra,
		},
	)


def upsert_stock_ledger_entry(
	name,
	item_code,
	warehouse,
	posting_date,
	voucher_type,
	voucher_no,
	voucher_detail_no,
	actual_qty,
	qty_after_transaction,
):
	rate = item_rate(item_code)
	stock_value = qty_after_transaction * rate
	upsert(
		"Stock Ledger Entry",
		name,
		{
			"item_code": item_code,
			"warehouse": warehouse,
			"posting_date": posting_date,
			"posting_time": "09:00:00",
			"posting_datetime": datetime.combine(posting_date, datetime.min.time()).replace(hour=9),
			"voucher_type": voucher_type,
			"voucher_no": voucher_no,
			"voucher_detail_no": voucher_detail_no,
			"actual_qty": actual_qty,
			"qty_after_transaction": qty_after_transaction,
			"incoming_rate": rate if actual_qty > 0 else 0,
			"outgoing_rate": rate if actual_qty < 0 else 0,
			"valuation_rate": rate,
			"stock_value": stock_value,
			"stock_value_difference": actual_qty * rate,
			"company": COMPANY,
			"stock_uom": "Nos",
			"fiscal_year": str(posting_date.year),
			"is_cancelled": 0,
			"to_rename": 0,
		},
	)


def add_custom_fields():
	create_custom_fields(
		{
			"Work Order": [
				{"fieldname": "demo_scenario", "label": "Demo Scenario", "fieldtype": "Data"},
				{"fieldname": "demo_production_line", "label": "Demo Production Line", "fieldtype": "Data"},
				{"fieldname": "demo_due_risk", "label": "Demo Due Risk", "fieldtype": "Small Text"},
				{"fieldname": "demo_sales_order", "label": "Demo Sales Order", "fieldtype": "Data"},
			],
			"Quality Inspection": [
				{"fieldname": "demo_scenario", "label": "Demo Scenario", "fieldtype": "Data"},
				{"fieldname": "demo_production_line", "label": "Demo Production Line", "fieldtype": "Data"},
				{"fieldname": "demo_defect_rate", "label": "Demo Defect Rate %", "fieldtype": "Percent"},
				{"fieldname": "demo_rejected_qty", "label": "Demo Rejected Qty", "fieldtype": "Float"},
				{"fieldname": "demo_root_cause", "label": "Demo Root Cause", "fieldtype": "Data"},
				{"fieldname": "demo_unit_cost", "label": "Demo Unit Cost", "fieldtype": "Currency"},
			],
			"Job Card": [
				{"fieldname": "demo_scenario", "label": "Demo Scenario", "fieldtype": "Data"},
				{"fieldname": "demo_production_line", "label": "Demo Production Line", "fieldtype": "Data"},
				{"fieldname": "demo_downtime_minutes", "label": "Demo Downtime Minutes", "fieldtype": "Float"},
				{"fieldname": "demo_downtime_reason", "label": "Demo Downtime Reason", "fieldtype": "Data"},
				{"fieldname": "demo_defect_rate", "label": "Demo Defect Rate %", "fieldtype": "Percent"},
				{"fieldname": "demo_unit_cost", "label": "Demo Unit Cost", "fieldtype": "Currency"},
			],
			"Sales Invoice": [
				{"fieldname": "demo_scenario", "label": "Demo Scenario", "fieldtype": "Data"},
				{"fieldname": "demo_collection_note", "label": "Demo Collection Note", "fieldtype": "Small Text"},
			],
			"Purchase Invoice": [
				{"fieldname": "demo_scenario", "label": "Demo Scenario", "fieldtype": "Data"},
				{"fieldname": "demo_payment_pressure", "label": "Demo Payment Pressure", "fieldtype": "Small Text"},
			],
			"Item": [
				{"fieldname": "demo_scenario", "label": "Demo Scenario", "fieldtype": "Data"},
				{"fieldname": "demo_safety_stock", "label": "Demo Safety Stock", "fieldtype": "Float"},
			],
		},
		ignore_validate=True,
	)
	frappe.clear_cache()


def ensure_groups_and_warehouses():
	for group in ["AI 原材料", "AI 半成品", "AI 成品", "AI 关键件"]:
		upsert(
			"Item Group",
			group,
			{
				"item_group_name": group,
				"parent_item_group": "All Item Groups",
				"is_group": 0,
			},
		)

	parent_wh = f"所有仓库 - {ABBR}"
	for wh in ["AI 原料仓", "AI 半成品仓", "AI 成品仓", "AI 车间线边仓"]:
		upsert(
			"Warehouse",
			f"{wh} - {ABBR}",
			{
				"warehouse_name": wh,
				"parent_warehouse": parent_wh,
				"company": COMPANY,
				"is_group": 0,
			},
		)


def ensure_items():
	items = [
		("AI-RM-MAGNET", "稀土永磁体", "AI 关键件", 180.0, 50),
		("AI-RM-COPPER", "高纯铜线", "AI 原材料", 38.0, 120),
		("AI-RM-STEEL", "硅钢片", "AI 原材料", 22.0, 100),
		("AI-RM-ABS", "ABS 注塑粒子", "AI 原材料", 12.0, 500),
		("AI-RM-PAINT", "工业涂层", "AI 原材料", 16.0, 80),
		("AI-SF-ROTOR", "LM-200 转子组件", "AI 半成品", 460.0, 20),
		("AI-SF-HOUSING", "HS-100 注塑外壳", "AI 半成品", 8.2, 200),
		("AI-FG-LM200", "工业电机 LM-200", "AI 成品", 1280.0, 10),
		("AI-FG-PUMP300", "泵控组件 PM-300", "AI 成品", 980.0, 8),
		("AI-FG-HS100", "外壳件 HS-100", "AI 成品", 8.2, 300),
	]
	for code, name, group, valuation, safety in items:
		upsert(
			"Item",
			code,
			{
				"item_code": code,
				"item_name": name,
				"item_group": group,
				"stock_uom": "Nos",
				"is_stock_item": 1,
				"include_item_in_manufacturing": 1,
				"valuation_rate": valuation,
				"standard_rate": valuation,
				"demo_safety_stock": safety,
				"demo_scenario": PREFIX,
			},
		)


def ensure_bins():
	raw_wh = f"AI 原料仓 - {ABBR}"
	fg_wh = f"AI 成品仓 - {ABBR}"
	stock = {
		("AI-RM-MAGNET", raw_wh): 18,
		("AI-RM-COPPER", raw_wh): 960,
		("AI-RM-STEEL", raw_wh): 740,
		("AI-RM-ABS", raw_wh): 12600,
		("AI-RM-PAINT", raw_wh): 380,
		("AI-FG-LM200", fg_wh): 12,
		("AI-FG-HS100", fg_wh): 1800,
	}
	for (item, warehouse), qty in stock.items():
		name = f"{item}-{warehouse}"
		upsert(
			"Bin",
			name,
			{
				"item_code": item,
				"warehouse": warehouse,
				"actual_qty": qty,
				"projected_qty": qty,
				"valuation_rate": frappe.db.get_value("Item", item, "valuation_rate") or 0,
				"stock_value": qty * (frappe.db.get_value("Item", item, "valuation_rate") or 0),
			},
		)


def ensure_boms():
	boms = {
		"AI-BOM-LM200-001": (
			"AI-FG-LM200",
			1,
			[
				("AI-RM-MAGNET", 2),
				("AI-RM-COPPER", 6),
				("AI-RM-STEEL", 4),
				("AI-SF-HOUSING", 1),
			],
		),
		"AI-BOM-HS100-001": ("AI-FG-HS100", 1, [("AI-RM-ABS", 1.12), ("AI-RM-PAINT", 0.03)]),
		"AI-BOM-PM300-001": (
			"AI-FG-PUMP300",
			1,
			[("AI-RM-COPPER", 4), ("AI-RM-STEEL", 3), ("AI-SF-HOUSING", 1)],
		),
	}
	for bom, (item, qty, rows) in boms.items():
		upsert(
			"BOM",
			bom,
			{
				"item": item,
				"company": COMPANY,
				"quantity": qty,
				"is_active": 1,
				"is_default": 1,
				"docstatus": 1,
				"currency": CURRENCY,
				"with_operations": 0,
			},
		)
		reset_children("BOM", bom, "BOM Item")
		for idx, (child_item, child_qty) in enumerate(rows, start=1):
			insert_child(
				"BOM Item",
				f"{bom}-ITEM-{idx}",
				"BOM",
				bom,
				"items",
				idx,
				{"item_code": child_item, "item_name": frappe.db.get_value("Item", child_item, "item_name"), "qty": child_qty, "uom": "Nos", "stock_qty": child_qty, "stock_uom": "Nos", "rate": frappe.db.get_value("Item", child_item, "valuation_rate") or 0},
			)


def ensure_parties():
	customers = [
		("AI-CUST-A", "A客户-华东电驱集团"),
		("AI-CUST-B", "B客户-南方装备制造"),
		("AI-CUST-C", "长江机器人"),
		("AI-CUST-D", "海川机电"),
		("AI-CUST-E", "北辰工业"),
		("AI-CUST-F", "西部自动化"),
		("AI-CUST-G", "同创精密"),
		("AI-CUST-H", "远航能源"),
		("AI-CUST-I", "星河制造"),
		("AI-CUST-J", "金石设备"),
	]
	for code, name in customers:
		upsert("Customer", code, {"customer_name": name, "customer_group": "All Customer Groups", "territory": "All Territories", "customer_type": "Company"})
	suppliers = [
		("AI-SUP-MAGNET", "赣州稀土磁材"),
		("AI-SUP-PLASTIC", "苏州工程塑料"),
		("AI-SUP-MOLD", "东莞模具维护"),
		("AI-SUP-COPPER", "江西铜业线材"),
		("AI-SUP-STEEL", "宝钢硅钢配送"),
		("AI-SUP-LOGISTICS", "顺达工业物流"),
	]
	for code, name in suppliers:
		upsert("Supplier", code, {"supplier_name": name, "supplier_group": "All Supplier Groups", "supplier_type": "Company"})


def ensure_purchase_orders_and_work_orders():
	raw_wh = f"AI 原料仓 - {ABBR}"
	wip_wh = f"AI 车间线边仓 - {ABBR}"
	fg_wh = f"AI 成品仓 - {ABBR}"
	cost_center = f"主 - {ABBR}"
	future_orders = [
		("WO-00045", "AI-FG-LM200", "AI-BOM-LM200-001", 20, date(2026, 7, 7), "AI-CUST-A", "缺料风险: 需要稀土永磁体40件, 当前库存18件, 采购PO-00012到货日2026-07-13, 晚于工单交期"),
		("AI-WO-00046", "AI-FG-PUMP300", "AI-BOM-PM300-001", 12, date(2026, 7, 6), "AI-CUST-C", ""),
		("AI-WO-00047", "AI-FG-HS100", "AI-BOM-HS100-001", 800, date(2026, 7, 8), "AI-CUST-D", ""),
		("AI-WO-00048", "AI-FG-LM200", "AI-BOM-LM200-001", 8, date(2026, 7, 10), "AI-CUST-E", ""),
		("AI-WO-00049", "AI-FG-HS100", "AI-BOM-HS100-001", 600, date(2026, 7, 11), "AI-CUST-F", ""),
	]

	for wo_name, item, _bom, qty, due, customer, _risk in future_orders:
		so = f"AI-SO-{wo_name[-5:]}"
		rate = item_rate(item) * 1.6
		upsert(
			"Sales Order",
			so,
			{
				"customer": customer,
				"company": COMPANY,
				"transaction_date": TODAY,
				"delivery_date": due,
				"currency": CURRENCY,
				"conversion_rate": 1,
				"selling_price_list": "Standard Selling",
				"price_list_currency": CURRENCY,
				"plc_conversion_rate": 1,
				"status": "To Deliver and Bill",
				"delivery_status": "Not Delivered",
				"billing_status": "Not Billed",
				"docstatus": 1,
				"total_qty": qty,
				"total": qty * rate,
				"net_total": qty * rate,
				"base_total": qty * rate,
				"base_net_total": qty * rate,
				"grand_total": qty * rate,
				"rounded_total": qty * rate,
				"base_grand_total": qty * rate,
				"cost_center": cost_center,
			},
		)
		reset_children("Sales Order", so, "Sales Order Item")
		insert_child(
			"Sales Order Item",
			f"{so}-ITEM-1",
			"Sales Order",
			so,
			"items",
			1,
			{
				"item_code": item,
				"item_name": item_name(item),
				"delivery_date": due,
				"qty": qty,
				"stock_qty": qty,
				"uom": "Nos",
				"stock_uom": "Nos",
				"conversion_factor": 1,
				"warehouse": fg_wh,
				"rate": rate,
				"amount": qty * rate,
				"net_rate": rate,
				"net_amount": qty * rate,
				"base_rate": rate,
				"base_amount": qty * rate,
				"base_net_rate": rate,
				"base_net_amount": qty * rate,
				"cost_center": cost_center,
			},
		)

	po = "PO-00012"
	upsert(
		"Purchase Order",
		po,
		{
			"supplier": "AI-SUP-MAGNET",
			"company": COMPANY,
			"transaction_date": TODAY,
			"schedule_date": TODAY + timedelta(days=14),
			"currency": CURRENCY,
			"conversion_rate": 1,
			"status": "To Receive and Bill",
			"docstatus": 1,
			"grand_total": 18000,
			"rounded_total": 18000,
			"per_received": 0,
			"per_billed": 0,
		},
	)
	reset_children("Purchase Order", po, "Purchase Order Item")
	insert_child(
		"Purchase Order Item",
		f"{po}-ITEM-1",
		"Purchase Order",
		po,
		"items",
		1,
		{"item_code": "AI-RM-MAGNET", "item_name": "稀土永磁体", "schedule_date": TODAY + timedelta(days=14), "qty": 100, "stock_qty": 100, "uom": "Nos", "stock_uom": "Nos", "rate": 180, "amount": 18000, "warehouse": raw_wh},
	)

	for name, item, bom, qty, due, customer, risk in future_orders:
		so = f"AI-SO-{name[-5:]}"
		upsert(
			"Work Order",
			name,
			{
				"company": COMPANY,
				"production_item": item,
				"item_name": frappe.db.get_value("Item", item, "item_name"),
				"bom_no": bom,
				"qty": qty,
				"produced_qty": 0,
				"wip_warehouse": wip_wh,
				"fg_warehouse": fg_wh,
				"planned_start_date": due - timedelta(days=3),
				"planned_end_date": due,
				"expected_delivery_date": due,
				"status": "Not Started",
				"docstatus": 1,
				"sales_order": so,
				"sales_order_item": f"{so}-ITEM-1",
				"demo_scenario": "缺料停线预警",
				"demo_production_line": "装配线",
				"demo_due_risk": risk,
				"demo_sales_order": so,
			},
		)
		reset_children("Work Order", name, "Work Order Item")
		for idx, child in enumerate(
			frappe.db.get_all("BOM Item", filters={"parent": bom}, fields=["item_code", "qty"]), start=1
		):
			insert_child(
				"Work Order Item",
				f"{name}-REQ-{idx}",
				"Work Order",
				name,
				"required_items",
				idx,
				{
					"item_code": child["item_code"],
					"item_name": frappe.db.get_value("Item", child["item_code"], "item_name"),
					"source_warehouse": raw_wh,
					"required_qty": child["qty"] * qty,
					"transferred_qty": 0,
					"consumed_qty": 0,
				},
			)


def month_end(year, month):
	return date(year, month, calendar.monthrange(year, month)[1])


def ensure_quality_history():
	raw_wh = f"AI 原料仓 - {ABBR}"
	fg_wh = f"AI 成品仓 - {ABBR}"
	cost_center = f"主 - {ABBR}"
	rates = [2.0, 2.4, 3.1, 3.8, 4.6, 5.4, 6.8, 8.1, 9.2, 10.4, 11.6, 12.4, 13.0]
	costs = [8.2, 8.35, 8.55, 8.8, 9.1, 9.45, 9.9, 10.25, 10.55, 10.85, 11.1, 11.3, 11.5]
	months = [(2025, m) for m in range(6, 13)] + [(2026, m) for m in range(1, 7)]
	for idx, (year, month) in enumerate(months):
		posting = month_end(year, month)
		qty = 1000 + (idx % 3) * 120
		defect = rates[idx]
		cost = costs[idx]
		wo = f"AI-HIST-HS100-{year}{month:02d}-B"
		upsert(
			"Work Order",
			wo,
			{
				"company": COMPANY,
				"production_item": "AI-FG-HS100",
				"item_name": "外壳件 HS-100",
				"bom_no": "AI-BOM-HS100-001",
				"qty": qty,
				"produced_qty": qty - round(qty * defect / 100),
				"planned_start_date": posting - timedelta(days=6),
				"planned_end_date": posting,
				"expected_delivery_date": posting,
				"status": "Completed",
				"docstatus": 1,
				"demo_scenario": "不良率与成本恶化",
				"demo_production_line": "注塑B",
			},
		)
		reset_children("Work Order", wo, "Work Order Item")
		for req_idx, (child_item, child_qty) in enumerate([("AI-RM-ABS", 1.12), ("AI-RM-PAINT", 0.03)], start=1):
			insert_child(
				"Work Order Item",
				f"{wo}-REQ-{req_idx}",
				"Work Order",
				wo,
				"required_items",
				req_idx,
				{
					"item_code": child_item,
					"item_name": item_name(child_item),
					"source_warehouse": raw_wh,
					"required_qty": child_qty * qty,
					"transferred_qty": child_qty * qty,
					"consumed_qty": child_qty * qty,
				},
			)
		upsert(
			"Quality Inspection",
			f"AI-QI-HS100-{year}{month:02d}-B",
			{
				"company": COMPANY,
				"naming_series": "MAT-QA-.YYYY.-",
				"item_code": "AI-FG-HS100",
				"item_name": "外壳件 HS-100",
				"reference_type": "Work Order",
				"reference_name": wo,
				"inspection_type": "In Process",
				"report_date": posting,
				"sample_size": qty,
				"status": "Rejected" if defect >= 10 else "Accepted",
				"docstatus": 1,
				"demo_scenario": "不良率与成本恶化",
				"demo_production_line": "注塑B",
				"demo_defect_rate": defect,
				"demo_rejected_qty": round(qty * defect / 100),
				"demo_root_cause": "模具磨损",
				"demo_unit_cost": cost,
			},
		)
		reset_children("Quality Inspection", f"AI-QI-HS100-{year}{month:02d}-B", "Quality Inspection Reading")
		insert_quality_readings(f"AI-QI-HS100-{year}{month:02d}-B", defect, cost, "模具磨损")
		upsert(
			"Job Card",
			f"AI-JC-HS100-{year}{month:02d}-B",
			{
				"company": COMPANY,
				"work_order": wo,
				"production_item": "AI-FG-HS100",
				"operation": "注塑",
				"workstation": "注塑B",
				"for_quantity": qty,
				"total_completed_qty": qty - round(qty * defect / 100),
				"posting_date": posting,
				"status": "Completed",
				"docstatus": 1,
				"demo_scenario": "不良率与成本恶化",
				"demo_production_line": "注塑B",
				"demo_downtime_minutes": 35 + idx * 18,
				"demo_downtime_reason": "模具磨损",
				"demo_defect_rate": defect,
				"demo_unit_cost": cost,
			},
		)
		reset_children("Job Card", f"AI-JC-HS100-{year}{month:02d}-B", "Job Card Time Log")
		insert_child(
			"Job Card Time Log",
			f"AI-JC-HS100-{year}{month:02d}-B-TIME-1",
			"Job Card",
			f"AI-JC-HS100-{year}{month:02d}-B",
			"time_logs",
			1,
			{
				"from_time": datetime.combine(posting - timedelta(days=2), datetime.min.time()).replace(hour=8),
				"to_time": datetime.combine(posting - timedelta(days=2), datetime.min.time()).replace(hour=16),
				"time_in_mins": 480,
				"completed_qty": qty - round(qty * defect / 100),
				"operation": "注塑",
			},
		)
		# Stable comparator lines so the trend is attributable to line B rather than market noise.
		for line, rate in [("注塑A", 2.1 + (idx % 2) * 0.2), ("装配线", 1.4 + (idx % 3) * 0.15)]:
			qi_name = f"AI-QI-HS100-{year}{month:02d}-{line}"
			upsert(
				"Quality Inspection",
				qi_name,
				{
					"company": COMPANY,
					"naming_series": "MAT-QA-.YYYY.-",
					"item_code": "AI-FG-HS100",
					"item_name": "外壳件 HS-100",
					"inspection_type": "In Process",
					"report_date": posting,
					"sample_size": qty,
					"status": "Accepted",
					"docstatus": 1,
					"demo_scenario": "不良率与成本恶化",
					"demo_production_line": line,
					"demo_defect_rate": rate,
					"demo_rejected_qty": round(qty * rate / 100),
					"demo_root_cause": "稳定运行",
					"demo_unit_cost": 8.1 + (idx % 2) * 0.1,
				},
			)
			reset_children("Quality Inspection", qi_name, "Quality Inspection Reading")
			insert_quality_readings(qi_name, rate, 8.1 + (idx % 2) * 0.1, "稳定运行")


def insert_quality_readings(parent, defect_rate, unit_cost, root_cause):
	readings = [
		("不良率%", defect_rate, 0, 8 if root_cause == "稳定运行" else 10),
		("单位成本", unit_cost, 0, 10 if root_cause == "稳定运行" else 12),
		("根因", root_cause, 0, 0),
	]
	for idx, (spec, value, min_value, max_value) in enumerate(readings, start=1):
		insert_child(
			"Quality Inspection Reading",
			f"{parent}-READ-{idx}",
			"Quality Inspection",
			parent,
			"readings",
			idx,
			{
				"specification": spec,
				"status": "Rejected" if spec == "不良率%" and defect_rate >= 10 else "Accepted",
				"value": str(value),
				"reading_value": str(value),
				"reading_1": str(value),
				"numeric": 0 if spec == "根因" else 1,
				"min_value": min_value,
				"max_value": max_value,
				"manual_inspection": 1,
			},
		)


def ensure_stock_movements():
	raw_wh = f"AI 原料仓 - {ABBR}"
	fg_wh = f"AI 成品仓 - {ABBR}"
	cost_center = f"主 - {ABBR}"
	target_stock = {
		("AI-RM-MAGNET", raw_wh): 18,
		("AI-RM-COPPER", raw_wh): 960,
		("AI-RM-STEEL", raw_wh): 740,
		("AI-RM-ABS", raw_wh): 12600,
		("AI-RM-PAINT", raw_wh): 380,
		("AI-FG-LM200", fg_wh): 12,
		("AI-FG-HS100", fg_wh): 1800,
	}
	months = [(2025, m) for m in range(6, 13)] + [(2026, m) for m in range(1, 7)]
	produced_total = 0
	consumed_abs = 0
	consumed_paint = 0
	for idx, (year, month) in enumerate(months):
		qty = 1000 + (idx % 3) * 120
		defect = [2.0, 2.4, 3.1, 3.8, 4.6, 5.4, 6.8, 8.1, 9.2, 10.4, 11.6, 12.4, 13.0][idx]
		completed = qty - round(qty * defect / 100)
		produced_total += completed
		consumed_abs += qty * 1.12
		consumed_paint += qty * 0.03

	opening_stock = dict(target_stock)
	opening_stock[("AI-RM-ABS", raw_wh)] += consumed_abs
	opening_stock[("AI-RM-PAINT", raw_wh)] += consumed_paint
	opening_stock[("AI-FG-HS100", fg_wh)] = 0

	balances = {}
	opening = "AI-SE-OPENING-STOCK"
	upsert_stock_entry(opening, date(2025, 6, 1), "Material Receipt", "Material Receipt", cost_center, remarks="AI Demo opening stock")
	reset_children("Stock Entry", opening, "Stock Entry Detail")
	frappe.db.delete("Stock Ledger Entry", {"voucher_no": opening})
	for idx, ((item, wh), qty) in enumerate(opening_stock.items(), start=1):
		detail = f"{opening}-ITEM-{idx}"
		insert_stock_entry_detail(opening, idx, item, qty, cost_center, t_warehouse=wh)
		balances[(item, wh)] = qty
		upsert_stock_ledger_entry(f"AI-SLE-{opening}-{idx}", item, wh, date(2025, 6, 1), "Stock Entry", opening, detail, qty, balances[(item, wh)])

	for idx, (year, month) in enumerate(months):
		posting = month_end(year, month)
		qty = 1000 + (idx % 3) * 120
		defect = [2.0, 2.4, 3.1, 3.8, 4.6, 5.4, 6.8, 8.1, 9.2, 10.4, 11.6, 12.4, 13.0][idx]
		completed = qty - round(qty * defect / 100)
		wo = f"AI-HIST-HS100-{year}{month:02d}-B"
		se = f"AI-SE-MFG-HS100-{year}{month:02d}"
		upsert_stock_entry(
			se,
			posting,
			"Manufacture",
			"Manufacture",
			cost_center,
			work_order=wo,
			from_bom=1,
			bom_no="AI-BOM-HS100-001",
			fg_completed_qty=completed,
			from_warehouse=raw_wh,
			to_warehouse=fg_wh,
			remarks=f"AI Demo manufacture {wo}",
		)
		reset_children("Stock Entry", se, "Stock Entry Detail")
		frappe.db.delete("Stock Ledger Entry", {"voucher_no": se})
		rows = [
			("AI-RM-ABS", qty * 1.12, raw_wh, None, -qty * 1.12),
			("AI-RM-PAINT", qty * 0.03, raw_wh, None, -qty * 0.03),
			("AI-FG-HS100", completed, None, fg_wh, completed),
		]
		for row_idx, (item, line_qty, source, target, actual_qty) in enumerate(rows, start=1):
			detail = f"{se}-ITEM-{row_idx}"
			insert_stock_entry_detail(
				se,
				row_idx,
				item,
				line_qty,
				cost_center,
				s_warehouse=source,
				t_warehouse=target,
				is_finished_item=1 if item == "AI-FG-HS100" else 0,
			)
			wh = source or target
			balances[(item, wh)] = balances.get((item, wh), 0) + actual_qty
			upsert_stock_ledger_entry(f"AI-SLE-{se}-{row_idx}", item, wh, posting, "Stock Entry", se, detail, actual_qty, balances[(item, wh)])

	adjust = "AI-SE-CURRENT-STOCK-ADJUSTMENT"
	upsert_stock_entry(adjust, TODAY, "Material Receipt", "Material Receipt", cost_center, remarks="AI Demo adjustment to designed current stock")
	reset_children("Stock Entry", adjust, "Stock Entry Detail")
	frappe.db.delete("Stock Ledger Entry", {"voucher_no": adjust})
	adjust_idx = 1
	for key, target_qty in target_stock.items():
		item, wh = key
		current_qty = balances.get(key, 0)
		diff = target_qty - current_qty
		if abs(diff) < 0.000001:
			continue
		detail = f"{adjust}-ITEM-{adjust_idx}"
		insert_stock_entry_detail(
			adjust,
			adjust_idx,
			item,
			abs(diff),
			cost_center,
			s_warehouse=wh if diff < 0 else None,
			t_warehouse=wh if diff > 0 else None,
		)
		balances[key] = target_qty
		upsert_stock_ledger_entry(f"AI-SLE-{adjust}-{adjust_idx}", item, wh, TODAY, "Stock Entry", adjust, detail, diff, target_qty)
		adjust_idx += 1


def ensure_financial_demo():
	receivable = f"1310 - 应收账款 - {ABBR}"
	payable = f"2110 - 应付账款 - {ABBR}"
	income = f"4110 - 销售 - {ABBR}"
	expense = f"5111 - 销货成本 - {ABBR}"
	bank = f"Demo Bank Account - {ABBR}"
	equity = f"3300 - 所有者权益期初余额 - {ABBR}"
	cost_center = f"主 - {ABBR}"

	invoices = [
		("AI-SINV-A-75D", "AI-CUST-A", 120000, TODAY - timedelta(days=75), "逾期75天: 大客户A未回款, 演示现金流危机主角"),
		("AI-SINV-B-68D", "AI-CUST-B", 60000, TODAY - timedelta(days=68), "逾期68天: 大客户B未回款, 演示现金流危机主角"),
		("AI-SINV-C-35D", "AI-CUST-C", 42000, TODAY - timedelta(days=35), "轻度逾期"),
		("AI-SINV-D-25D", "AI-CUST-D", 36000, TODAY - timedelta(days=25), "未到严重逾期"),
		("AI-SINV-E-18D", "AI-CUST-E", 28000, TODAY - timedelta(days=18), "正常账期"),
		("AI-SINV-F-10D", "AI-CUST-F", 30000, TODAY - timedelta(days=10), "正常账期"),
	]
	for name, customer, amount, posting, note in invoices:
		due_date = posting if customer in {"AI-CUST-A", "AI-CUST-B"} else posting + timedelta(days=30)
		upsert(
			"Sales Invoice",
			name,
			{
				"customer": customer,
				"company": COMPANY,
				"posting_date": posting,
				"due_date": due_date,
				"currency": CURRENCY,
				"conversion_rate": 1,
				"selling_price_list": "Standard Selling",
				"price_list_currency": CURRENCY,
				"plc_conversion_rate": 1,
				"debit_to": receivable,
				"grand_total": amount,
				"rounded_total": amount,
				"base_grand_total": amount,
				"outstanding_amount": amount,
				"status": "Overdue" if due_date < TODAY else "Unpaid",
				"docstatus": 1,
				"demo_scenario": "利润现金背离",
				"demo_collection_note": note,
			},
		)
		reset_children("Sales Invoice", name, "Sales Invoice Item")
		insert_child(
			"Sales Invoice Item",
			f"{name}-ITEM-1",
			"Sales Invoice",
			name,
			"items",
			1,
			{"item_code": "AI-FG-LM200", "item_name": "工业电机 LM-200", "qty": 1, "stock_qty": 1, "uom": "Nos", "stock_uom": "Nos", "rate": amount, "amount": amount, "base_rate": amount, "base_amount": amount, "income_account": income, "cost_center": cost_center},
		)
		upsert_payment_ledger_entry(
			f"AI-PLE-{name}",
			"Receivable",
			receivable,
			"Customer",
			customer,
			"Sales Invoice",
			name,
			posting,
			due_date,
			amount,
			cost_center,
			note,
		)
		upsert_gl_entry(
			f"AI-GL-{name}-AR",
			posting,
			receivable,
			amount,
			0,
			"Sales Invoice",
			name,
			cost_center,
			against=income,
			party_type="Customer",
			party=customer,
			against_voucher_type="Sales Invoice",
			against_voucher=name,
			due_date=due_date,
		)
		upsert_gl_entry(
			f"AI-GL-{name}-INC",
			posting,
			income,
			0,
			amount,
			"Sales Invoice",
			name,
			cost_center,
			against=receivable,
			against_voucher_type="Sales Invoice",
			against_voucher=name,
			due_date=due_date,
		)

	purchases = [
		("AI-PINV-MAGNET-01", "AI-SUP-MAGNET", 86000),
		("AI-PINV-PLASTIC-01", "AI-SUP-PLASTIC", 42000),
		("AI-PINV-COPPER-01", "AI-SUP-COPPER", 36000),
		("AI-PINV-MOLD-01", "AI-SUP-MOLD", 20000),
	]
	for name, supplier, amount in purchases:
		upsert(
			"Purchase Invoice",
			name,
			{
				"supplier": supplier,
				"company": COMPANY,
				"posting_date": TODAY - timedelta(days=20),
				"due_date": date(2026, 6, 30),
				"currency": CURRENCY,
				"conversion_rate": 1,
				"buying_price_list": "Standard Buying",
				"price_list_currency": CURRENCY,
				"plc_conversion_rate": 1,
				"credit_to": payable,
				"grand_total": amount,
				"rounded_total": amount,
				"base_grand_total": amount,
				"outstanding_amount": amount,
				"status": "Unpaid",
				"docstatus": 1,
				"demo_scenario": "利润现金背离",
				"demo_payment_pressure": "月底到期, 与银行透支和逾期应收共同构成付款压力",
			},
		)
		reset_children("Purchase Invoice", name, "Purchase Invoice Item")
		insert_child(
			"Purchase Invoice Item",
			f"{name}-ITEM-1",
			"Purchase Invoice",
			name,
			"items",
			1,
			{"item_code": "AI-RM-MAGNET", "item_name": "稀土永磁体", "qty": 1, "stock_qty": 1, "uom": "Nos", "stock_uom": "Nos", "rate": amount, "amount": amount, "base_rate": amount, "base_amount": amount, "expense_account": expense, "cost_center": cost_center},
		)
		upsert_payment_ledger_entry(
			f"AI-PLE-{name}",
			"Payable",
			payable,
			"Supplier",
			supplier,
			"Purchase Invoice",
			name,
			TODAY - timedelta(days=20),
			date(2026, 6, 30),
			amount,
			cost_center,
			"月底到期, 与银行透支和逾期应收共同构成付款压力",
		)
		upsert_gl_entry(
			f"AI-GL-{name}-EXP",
			TODAY - timedelta(days=20),
			expense,
			amount,
			0,
			"Purchase Invoice",
			name,
			cost_center,
			against=payable,
			against_voucher_type="Purchase Invoice",
			against_voucher=name,
			due_date=date(2026, 6, 30),
		)
		upsert_gl_entry(
			f"AI-GL-{name}-AP",
			TODAY - timedelta(days=20),
			payable,
			0,
			amount,
			"Purchase Invoice",
			name,
			cost_center,
			against=expense,
			party_type="Supplier",
			party=supplier,
			against_voucher_type="Purchase Invoice",
			against_voucher=name,
			due_date=date(2026, 6, 30),
		)

	# Balanced GL snapshot for finance questions: profit 109,240, AR 316,000, AP 184,000, bank -117,854.
	# AR/AP and revenue/vendor expense now come from the real invoices above. This entry only keeps the
	# bank overdraft, extra COGS adjustment, and opening equity balance needed for the demo story.
	je = "AI-JE-CASH-CRISIS-SNAPSHOT"
	gl_rows = [
		(expense, 22760, 0, None, None, "AI Demo extra COGS adjustment"),
		(equity, 95094, 0, None, None, "AI Demo opening equity bridge"),
		(bank, 0, 117854, None, None, "AI Demo bank overdraft"),
	]
	upsert_journal_entry(je, TODAY, 117854, 117854, "AI Demo cash crisis snapshot")
	reset_children("Journal Entry", je, "Journal Entry Account")
	for idx, (account, debit, credit, party_type, party, note) in enumerate(gl_rows, start=1):
		insert_journal_account(
			je,
			idx,
			account,
			debit,
			credit,
			cost_center,
			party_type=party_type,
			party=party,
			user_remark=note,
			against_account="AI Demo cash crisis snapshot",
		)
	frappe.db.delete("GL Entry", {"voucher_no": je})
	for idx, (account, debit, credit, party_type, party, note) in enumerate(gl_rows, start=1):
		upsert_gl_entry(
			f"{je}-{idx}",
			TODAY,
			account,
			debit,
			credit,
			"Journal Entry",
			je,
			cost_center,
			against="AI Demo cash crisis snapshot",
			party_type=party_type,
			party=party,
			remarks=note,
		)


def seed():
	frappe.flags.ignore_permissions = True
	add_custom_fields()
	ensure_groups_and_warehouses()
	ensure_items()
	ensure_bins()
	ensure_boms()
	ensure_parties()
	ensure_purchase_orders_and_work_orders()
	ensure_quality_history()
	ensure_stock_movements()
	ensure_bins()
	ensure_financial_demo()
	frappe.db.commit()
	print(
		{
			"company": COMPANY,
			"critical_item": "AI-RM-MAGNET",
			"magnet_stock": 18,
			"magnet_safety_stock": 50,
			"risk_work_order": "WO-00045",
			"late_purchase_order": "PO-00012",
			"quality_trend": "HS-100 defect rate 2% -> 13% on 注塑B from Jun 2025 to Jun 2026",
			"finance_trap": "profit 109240, bank -117854, AR 316000, overdue AR over 60 days 180000",
		}
	)


if __name__ == "__main__":
	seed()
