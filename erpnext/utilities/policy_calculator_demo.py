import json
import math
from datetime import date

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


POLICY_CODE = "PRMF-2025-0115-0088"
POLICY_NAME = "2025年心脏介入产品组 Novastent-DES 促销政策"
DEALER_CODE = "HW-DEALER-CD-BOMAI"
DEALER_NAME = "成都博迈医疗器械有限公司"
PRODUCT_CODE = "HW-NOVASTENT-DES"
PRODUCT_NAME = "Novastent-DES 药物洗脱冠脉支架"
UNIT_PRICE = 2800
DISCOUNT_FACTOR = 0.91


PERIOD_DATA = [
	{
		"period": "2025 Q1",
		"quarter": "Q1",
		"posting_date": date(2025, 3, 31),
		"target_implants": 80,
		"actual_implants": 92,
		"pis_purchase_rate": 108,
		"pis_implant_rate": 105,
	},
	{
		"period": "2025 Q2",
		"quarter": "Q2",
		"posting_date": date(2025, 6, 30),
		"target_implants": 120,
		"actual_implants": 108,
		"pis_purchase_rate": 102,
		"pis_implant_rate": 101,
	},
	{
		"period": "2025 Q3",
		"quarter": "Q3",
		"posting_date": date(2025, 9, 30),
		"target_implants": 120,
		"actual_implants": 151,
		"pis_purchase_rate": 112,
		"pis_implant_rate": 108,
	},
	{
		"period": "2025 Q4",
		"quarter": "Q4",
		"posting_date": date(2025, 12, 31),
		"target_implants": 120,
		"actual_implants": 154,
		"pis_purchase_rate": 115,
		"pis_implant_rate": 110,
	},
]


def _valid_fields(doctype):
	return {df.fieldname for df in frappe.get_meta(doctype).fields} | {"name", "owner", "docstatus"}


def _clean_dict(doctype, values):
	fields = _valid_fields(doctype)
	return {key: value for key, value in values.items() if key in fields}


def _upsert(doctype, name, values):
	values = _clean_dict(doctype, values)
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


def _reset_children(parenttype, parent, childtype):
	frappe.db.delete(childtype, {"parenttype": parenttype, "parent": parent})


def _insert_child(childtype, name, parenttype, parent, parentfield, idx, values):
	values = _clean_dict(childtype, values)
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


def _first_or_default(doctype, default_name):
	if frappe.db.exists(doctype, default_name):
		return default_name
	values = frappe.get_all(doctype, order_by="creation asc", pluck="name", limit=1)
	if values:
		return values[0]
	return default_name


def _company():
	company = frappe.db.get_single_value("Global Defaults", "default_company")
	if company:
		return company
	companies = frappe.get_all("Company", order_by="creation asc", pluck="name", limit=1)
	if companies:
		return companies[0]
	frappe.throw("No Company found. Please complete ERPNext setup before seeding policy demo data.")


def _abbr(company):
	return frappe.db.get_value("Company", company, "abbr") or "CO"


def _currency(company):
	return frappe.db.get_value("Company", company, "default_currency") or "CNY"


def _cost_center(company):
	abbr = _abbr(company)
	default_name = f"主 - {abbr}"
	if frappe.db.exists("Cost Center", default_name):
		return default_name
	values = frappe.get_all("Cost Center", filters={"company": company, "is_group": 0}, pluck="name", limit=1)
	return values[0] if values else None


def _warehouse(company):
	abbr = _abbr(company)
	for name in (f"Stores - {abbr}", f"成品仓 - {abbr}", f"AI 成品仓 - {abbr}"):
		if frappe.db.exists("Warehouse", name):
			return name
	values = frappe.get_all("Warehouse", filters={"company": company, "is_group": 0}, pluck="name", limit=1)
	return values[0] if values else None


def _add_custom_fields():
	create_custom_fields(
		{
			"Promotional Scheme": [
				{"fieldname": "policy_demo_section", "label": "Policy Calculator Demo", "fieldtype": "Section Break"},
				{"fieldname": "policy_code", "label": "Policy Code", "fieldtype": "Data", "unique": 1},
				{"fieldname": "policy_type", "label": "Policy Type", "fieldtype": "Data"},
				{"fieldname": "policy_cycle", "label": "Policy Cycle", "fieldtype": "Data"},
				{"fieldname": "policy_settlement", "label": "Policy Settlement", "fieldtype": "Data"},
				{"fieldname": "policy_discount_factor", "label": "Discount Factor", "fieldtype": "Float"},
				{"fieldname": "policy_buy_qty", "label": "Buy Qty", "fieldtype": "Int"},
				{"fieldname": "policy_gift_qty_t1", "label": "Gift Qty T1", "fieldtype": "Int"},
				{"fieldname": "policy_gift_qty_t2", "label": "Gift Qty T2", "fieldtype": "Int"},
				{"fieldname": "policy_t2_min_rate", "label": "T2 Min Implant Rate", "fieldtype": "Percent"},
				{"fieldname": "policy_annual_trace_rate", "label": "Annual Trace Rate", "fieldtype": "Percent"},
				{"fieldname": "policy_parse_json", "label": "Policy Parse JSON", "fieldtype": "Long Text"},
			],
			"Customer": [
				{"fieldname": "policy_demo_section", "label": "Policy Calculator Demo", "fieldtype": "Section Break"},
				{"fieldname": "policy_sap_id", "label": "Policy SAP ID", "fieldtype": "Data"},
				{"fieldname": "policy_demo_tag", "label": "Policy Demo Tag", "fieldtype": "Data"},
			],
			"Item": [
				{"fieldname": "policy_demo_section", "label": "Policy Calculator Demo", "fieldtype": "Section Break"},
				{"fieldname": "policy_line", "label": "Policy Product Line", "fieldtype": "Data"},
				{"fieldname": "policy_demo_tag", "label": "Policy Demo Tag", "fieldtype": "Data"},
			],
			"Sales Invoice": [
				{"fieldname": "policy_demo_section", "label": "Policy Calculator Demo", "fieldtype": "Section Break"},
				{"fieldname": "policy_code", "label": "Policy Code", "fieldtype": "Data"},
				{"fieldname": "policy_period", "label": "Policy Period", "fieldtype": "Data"},
				{"fieldname": "policy_quarter", "label": "Policy Quarter", "fieldtype": "Data"},
				{"fieldname": "policy_target_implants", "label": "Target Implants", "fieldtype": "Float"},
				{"fieldname": "policy_actual_implants", "label": "Actual Implants", "fieldtype": "Float"},
				{"fieldname": "policy_unit_price", "label": "Purchase Unit Price", "fieldtype": "Currency"},
				{"fieldname": "policy_pis_purchase_rate", "label": "PIS Purchase Rate", "fieldtype": "Percent"},
				{"fieldname": "policy_pis_implant_rate", "label": "PIS Implant Rate", "fieldtype": "Percent"},
				{"fieldname": "policy_prev_reward_amount", "label": "Previous Reward Amount", "fieldtype": "Currency"},
				{"fieldname": "policy_applied_threshold", "label": "Applied Threshold", "fieldtype": "Data"},
				{"fieldname": "policy_reward_amount", "label": "Reward Amount", "fieldtype": "Currency"},
				{"fieldname": "policy_gift_qty", "label": "Gift Qty", "fieldtype": "Float"},
				{"fieldname": "policy_calc_json", "label": "Policy Calculation JSON", "fieldtype": "Long Text"},
			],
		},
		ignore_validate=True,
	)
	frappe.clear_cache()


def _policy_payload():
	return {
		"policy_code": POLICY_CODE,
		"policy_type": "BUY_GIFT",
		"policy_name": POLICY_NAME,
		"effective_period": {"from": "2025-01-01", "to": "2025-12-31"},
		"cycle": "quarterly",
		"settlement": "annually",
		"product": {"item_code": PRODUCT_CODE, "item_name": PRODUCT_NAME, "line": "LINE3"},
		"dealer": {"customer": DEALER_CODE, "customer_name": DEALER_NAME, "sap_id": "SAP-CD-BOMAI-2025"},
		"reward": {
			"buy_qty": 10,
			"gift_qty_t1": 4,
			"gift_qty_t2": 2,
			"discount_factor": DISCOUNT_FACTOR,
			"deduct_prev": True,
			"round_down": True,
			"cap_amount": None,
			"reward_form": "gift_product",
		},
		"thresholds": [
			{
				"id": "T1",
				"conditions": [
					"PIS commercial purchase rate >= 100%",
					"PIS implant rate >= 100%",
					"Novastent-DES implant rate >= 100%",
				],
				"gift_qty": 4,
			},
			{
				"id": "T2",
				"conditions": [
					"PIS commercial purchase rate >= 100%",
					"PIS implant rate >= 100%",
					"80% <= Novastent-DES implant rate < 100%",
				],
				"gift_qty": 2,
			},
		],
		"annual_trace": {
			"enabled": True,
			"condition": "annual Novastent-DES implant rate >= 110%",
			"gift_qty": 4,
		},
	}


def _threshold(row, force_trace=False):
	implant_rate = row["actual_implants"] / row["target_implants"] * 100
	if force_trace:
		return "T1", 4, implant_rate
	if row["pis_purchase_rate"] >= 100 and row["pis_implant_rate"] >= 100 and implant_rate >= 100:
		return "T1", 4, implant_rate
	if row["pis_purchase_rate"] >= 100 and row["pis_implant_rate"] >= 100 and implant_rate >= 80:
		return "T2", 2, implant_rate
	return "NO_REWARD", 0, implant_rate


def _calc_one(row, prev_reward_amount=0, force_trace=False):
	threshold, gift_qty, implant_rate = _threshold(row, force_trace=force_trace)
	base_amount = row["actual_implants"] * UNIT_PRICE * DISCOUNT_FACTOR
	prev_deduction = prev_reward_amount if gift_qty else 0
	net_base = max(base_amount - prev_deduction, 0)
	raw_reward_amount = net_base * (gift_qty / 10) if gift_qty else 0
	unit_gift_value = UNIT_PRICE * DISCOUNT_FACTOR
	final_gift_qty = math.floor(raw_reward_amount / unit_gift_value) if gift_qty else 0
	reward_amount = final_gift_qty * unit_gift_value

	return {
		"period": row["period"],
		"quarter": row["quarter"],
		"target_implants": row["target_implants"],
		"actual_implants": row["actual_implants"],
		"implant_rate": round(implant_rate, 2),
		"pis_purchase_rate": row["pis_purchase_rate"],
		"pis_implant_rate": row["pis_implant_rate"],
		"applied_threshold": threshold,
		"buy_qty": 10,
		"gift_qty": gift_qty,
		"unit_price": UNIT_PRICE,
		"discount_factor": DISCOUNT_FACTOR,
		"unit_gift_value": round(unit_gift_value, 2),
		"base_amount": round(base_amount, 2),
		"prev_reward_amount": round(prev_deduction, 2),
		"net_base": round(net_base, 2),
		"raw_reward_amount": round(raw_reward_amount, 2),
		"reward_amount": round(reward_amount, 2),
		"gift_count": final_gift_qty,
		"formula": f"({row['actual_implants']} x {UNIT_PRICE} x {DISCOUNT_FACTOR} - {round(prev_deduction, 2)}) x {gift_qty}/10",
	}


def _calculate_all(force_trace=False):
	results = []
	prev_reward_amount = 0
	for row in PERIOD_DATA:
		result = _calc_one(row, prev_reward_amount=prev_reward_amount, force_trace=force_trace)
		results.append(result)
		prev_reward_amount = result["reward_amount"]
	return results


def _ensure_master_data(company):
	currency = _currency(company)
	customer_group = _first_or_default("Customer Group", "All Customer Groups")
	territory = _first_or_default("Territory", "All Territories")
	item_group = _first_or_default("Item Group", "Products")
	warehouse = _warehouse(company)

	_upsert(
		"Customer",
		DEALER_CODE,
		{
			"customer_name": DEALER_NAME,
			"customer_group": customer_group,
			"territory": territory,
			"customer_type": "Company",
			"policy_sap_id": "SAP-CD-BOMAI-2025",
			"policy_demo_tag": POLICY_CODE,
		},
	)

	_upsert(
		"Item",
		PRODUCT_CODE,
		{
			"item_code": PRODUCT_CODE,
			"item_name": PRODUCT_NAME,
			"item_group": item_group,
			"stock_uom": "Nos",
			"is_stock_item": 1,
			"valuation_rate": UNIT_PRICE,
			"standard_rate": UNIT_PRICE,
			"policy_line": "LINE3",
			"policy_demo_tag": POLICY_CODE,
		},
	)

	if warehouse:
		_upsert(
			"Item Price",
			f"{PRODUCT_CODE}-STANDARD-SELLING",
			{
				"price_list": "Standard Selling",
				"item_code": PRODUCT_CODE,
				"uom": "Nos",
				"currency": currency,
				"price_list_rate": UNIT_PRICE,
			},
		)

	return warehouse


def _ensure_policy(company):
	currency = _currency(company)
	policy = _policy_payload()
	_upsert(
		"Promotional Scheme",
		POLICY_CODE,
		{
			"apply_on": "Item Code",
			"disable": 0,
			"selling": 1,
			"buying": 0,
			"applicable_for": "Customer",
			"valid_from": date(2025, 1, 1),
			"valid_upto": date(2025, 12, 31),
			"company": company,
			"currency": currency,
			"policy_code": POLICY_CODE,
			"policy_type": "BUY_GIFT",
			"policy_cycle": "quarterly",
			"policy_settlement": "annually",
			"policy_discount_factor": DISCOUNT_FACTOR,
			"policy_buy_qty": 10,
			"policy_gift_qty_t1": 4,
			"policy_gift_qty_t2": 2,
			"policy_t2_min_rate": 80,
			"policy_annual_trace_rate": 110,
			"policy_parse_json": json.dumps(policy, ensure_ascii=False, indent=2),
		},
	)

	_reset_children("Promotional Scheme", POLICY_CODE, "Pricing Rule Item Code")
	_insert_child(
		"Pricing Rule Item Code",
		f"{POLICY_CODE}-ITEM-1",
		"Promotional Scheme",
		POLICY_CODE,
		"items",
		1,
		{"item_code": PRODUCT_CODE, "uom": "Nos"},
	)
	_reset_children("Promotional Scheme", POLICY_CODE, "Customer Item")
	_insert_child(
		"Customer Item",
		f"{POLICY_CODE}-CUSTOMER-1",
		"Promotional Scheme",
		POLICY_CODE,
		"customer",
		1,
		{"customer": DEALER_CODE},
	)
	_reset_children("Promotional Scheme", POLICY_CODE, "Promotional Scheme Product Discount")
	for idx, (threshold, gift_qty) in enumerate((("T1: 10减4", 4), ("T2: 10减2", 2)), start=1):
		_insert_child(
			"Promotional Scheme Product Discount",
			f"{POLICY_CODE}-GIFT-{idx}",
			"Promotional Scheme",
			POLICY_CODE,
			"product_discount_slabs",
			idx,
			{
				"rule_description": f"{threshold}; discount_factor={DISCOUNT_FACTOR}; annual_trace=110%",
				"min_qty": 10,
				"same_item": 1,
				"free_item": PRODUCT_CODE,
				"free_qty": gift_qty,
				"free_item_uom": "Nos",
				"free_item_rate": UNIT_PRICE * DISCOUNT_FACTOR,
				"round_free_qty": 1,
			},
		)


def _ensure_sales_invoices(company, warehouse):
	currency = _currency(company)
	cost_center = _cost_center(company)
	results = _calculate_all()

	for row, result in zip(PERIOD_DATA, results, strict=True):
		name = f"HW-POLICY-SINV-{row['quarter']}-2025"
		amount = row["actual_implants"] * UNIT_PRICE
		_upsert(
			"Sales Invoice",
			name,
			{
				"customer": DEALER_CODE,
				"customer_name": DEALER_NAME,
				"company": company,
				"posting_date": row["posting_date"],
				"due_date": row["posting_date"],
				"set_posting_time": 1,
				"currency": currency,
				"conversion_rate": 1,
				"selling_price_list": "Standard Selling",
				"price_list_currency": currency,
				"plc_conversion_rate": 1,
				"debit_to": frappe.db.get_value(
					"Account", {"company": company, "account_type": "Receivable", "is_group": 0}, "name"
				),
				"docstatus": 1,
				"status": "Paid",
				"total_qty": row["actual_implants"],
				"total": amount,
				"net_total": amount,
				"base_total": amount,
				"base_net_total": amount,
				"grand_total": amount,
				"rounded_total": amount,
				"base_grand_total": amount,
				"base_rounded_total": amount,
				"outstanding_amount": 0,
				"policy_code": POLICY_CODE,
				"policy_period": row["period"],
				"policy_quarter": row["quarter"],
				"policy_target_implants": row["target_implants"],
				"policy_actual_implants": row["actual_implants"],
				"policy_unit_price": UNIT_PRICE,
				"policy_pis_purchase_rate": row["pis_purchase_rate"],
				"policy_pis_implant_rate": row["pis_implant_rate"],
				"policy_prev_reward_amount": result["prev_reward_amount"],
				"policy_applied_threshold": result["applied_threshold"],
				"policy_reward_amount": result["reward_amount"],
				"policy_gift_qty": result["gift_count"],
				"policy_calc_json": json.dumps(result, ensure_ascii=False, indent=2),
			},
		)

		_reset_children("Sales Invoice", name, "Sales Invoice Item")
		_insert_child(
			"Sales Invoice Item",
			f"{name}-ITEM-1",
			"Sales Invoice",
			name,
			"items",
			1,
			{
				"item_code": PRODUCT_CODE,
				"item_name": PRODUCT_NAME,
				"description": PRODUCT_NAME,
				"qty": row["actual_implants"],
				"stock_qty": row["actual_implants"],
				"uom": "Nos",
				"stock_uom": "Nos",
				"conversion_factor": 1,
				"warehouse": warehouse,
				"rate": UNIT_PRICE,
				"amount": amount,
				"net_rate": UNIT_PRICE,
				"net_amount": amount,
				"base_rate": UNIT_PRICE,
				"base_amount": amount,
				"base_net_rate": UNIT_PRICE,
				"base_net_amount": amount,
				"cost_center": cost_center,
			},
		)


def _annual_summary():
	standard_results = _calculate_all()
	trace_results = _calculate_all(force_trace=True)
	total_target = sum(row["target_implants"] for row in PERIOD_DATA)
	total_actual = sum(row["actual_implants"] for row in PERIOD_DATA)
	annual_rate = total_actual / total_target * 100
	standard_reward = sum(row["reward_amount"] for row in standard_results)
	trace_reward = sum(row["reward_amount"] for row in trace_results)

	return {
		"total_target_implants": total_target,
		"total_actual_implants": total_actual,
		"annual_implant_rate": round(annual_rate, 2),
		"annual_trace_triggered": annual_rate >= 110,
		"standard_reward_total": round(standard_reward, 2),
		"annual_trace_reward_total": round(trace_reward, 2),
		"trace_true_up_amount": round(max(trace_reward - standard_reward, 0), 2),
	}


@frappe.whitelist()
def seed_demo_data():
	"""Create realistic policy calculator demo data in the current ERPNext site."""
	frappe.flags.ignore_permissions = True
	company = _company()
	_add_custom_fields()
	warehouse = _ensure_master_data(company)
	_ensure_policy(company)
	_ensure_sales_invoices(company, warehouse)
	frappe.db.commit()

	return {
		"ok": True,
		"company": company,
		"policy_code": POLICY_CODE,
		"policy_name": POLICY_NAME,
		"dealer": DEALER_CODE,
		"product": PRODUCT_CODE,
		"sales_invoices": [f"HW-POLICY-SINV-{row['quarter']}-2025" for row in PERIOD_DATA],
		"annual_summary": _annual_summary(),
	}


@frappe.whitelist()
def get_policy_demo_payload(policy_code=POLICY_CODE):
	if policy_code != POLICY_CODE:
		frappe.throw(f"Unknown demo policy_code: {policy_code}")

	return {
		"policy": _policy_payload(),
		"quarter_inputs": PERIOD_DATA,
		"quarter_results": _calculate_all(),
		"annual_summary": _annual_summary(),
	}


@frappe.whitelist()
def calculate_policy_reward(policy_code=POLICY_CODE, force_annual_trace=False):
	if policy_code != POLICY_CODE:
		frappe.throw(f"Unknown demo policy_code: {policy_code}")

	force_trace = str(force_annual_trace).lower() in {"1", "true", "yes"}
	return {
		"policy_code": POLICY_CODE,
		"force_annual_trace": force_trace,
		"quarter_results": _calculate_all(force_trace=force_trace),
		"annual_summary": _annual_summary(),
	}
