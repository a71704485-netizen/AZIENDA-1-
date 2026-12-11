from copy import deepcopy
from typing import Any, Dict, List

_CUSTOMER_SECTIONS = {"customers", "invoices", "express-invoices", "orders", "deliveries", "client-payments", "express-client-payments"}
_STOCK_SECTIONS = {"stock", "production", "orders", "deliveries", "grv"}
_SCHEMAS = {
    "search_customers": ("Search customers that the authenticated user is authorized to see.", {"query": {"type": "string", "maxLength": 100}}, ["query"]),
    "search_invoices": ("Search invoices within an authorized invoice type.", {"query": {"type": "string", "maxLength": 100}, "invoice_type": {"type": "string", "enum": []}}, ["query", "invoice_type"]),
    "search_payments": ("Search read-only payment records in an authorized payment section.", {"query": {"type": "string", "maxLength": 100}, "invoice_type": {"type": "string", "enum": []}}, ["query", "invoice_type"]),
    "search_orders": ("Search orders the authenticated user is authorized to see.", {"query": {"type": "string", "maxLength": 100}}, ["query"]),
    "search_expenses": ("Search expenses the authenticated user is authorized to see.", {"query": {"type": "string", "maxLength": 100}}, ["query"]),
    "search_stock": ("Search current stock quantities. Never returns stock costs.", {"query": {"type": "string", "maxLength": 100}}, ["query"]),
    "search_production": ("Search production records the authenticated user is authorized to see.", {"query": {"type": "string", "maxLength": 100}}, ["query"]),
}


def _tool(name):
    description, properties, required = _SCHEMAS[name]
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": deepcopy(properties),
                "required": required,
                "additionalProperties": False,
            },
        },
    }


def _invoice_types(sections):
    types = []
    if sections.intersection({"invoices", "client-payments"}):
        types.append("standard")
    if sections.intersection({"express-invoices", "express-client-payments"}):
        types.append("express")
    return types


def assistant_tools_for_user(user: Dict[str, Any], restricted: bool) -> List[Dict[str, Any]]:
    if not restricted:
        sections = {"customers", "invoices", "express-invoices", "client-payments", "express-client-payments", "orders", "expenses", "stock", "production"}
    else:
        sections = set(user.get("worker_allowed_sections") or [])
        if user.get("worker_stock_only"):
            sections.add("stock")
    tools = []
    if sections.intersection(_CUSTOMER_SECTIONS):
        tools.append(_tool("search_customers"))
    invoice_types = _invoice_types(sections)
    if invoice_types:
        tool = _tool("search_invoices")
        tool["function"]["parameters"]["properties"]["invoice_type"]["enum"] = invoice_types
        tools.append(tool)
    payment_types = [
        kind for kind, section in (("standard", "client-payments"), ("express", "express-client-payments"))
        if section in sections
    ]
    if payment_types:
        tool = _tool("search_payments")
        tool["function"]["parameters"]["properties"]["invoice_type"]["enum"] = payment_types
        tools.append(tool)
    for name, section in (
        ("search_orders", "orders"),
        ("search_expenses", "expenses"),
        ("search_production", "production"),
    ):
        if section in sections:
            tools.append(_tool(name))
    if sections.intersection(_STOCK_SECTIONS):
        tools.append(_tool("search_stock"))
    return tools


def validate_assistant_tool_call(user: Dict[str, Any], restricted: bool, name: str, arguments: Any) -> Dict[str, str]:
    if not isinstance(arguments, dict):
        raise ValueError("The assistant returned invalid tool arguments.")
    allowed = {tool["function"]["name"]: tool for tool in assistant_tools_for_user(user, restricted)}
    tool = allowed.get(name)
    if not tool:
        raise ValueError("The requested ERP data is not available to this user.")
    properties = tool["function"]["parameters"]["properties"]
    if set(arguments) != set(tool["function"]["parameters"]["required"]):
        raise ValueError("The assistant returned invalid tool arguments.")
    query = arguments.get("query")
    if not isinstance(query, str) or len(query) > 100:
        raise ValueError("The assistant returned an invalid search query.")
    result = {"query": query.strip()}
    if "invoice_type" in properties:
        invoice_type = arguments.get("invoice_type")
        if invoice_type not in properties["invoice_type"]["enum"]:
            raise ValueError("The requested invoice or payment type is not available to this user.")
        result["invoice_type"] = invoice_type
    return result
