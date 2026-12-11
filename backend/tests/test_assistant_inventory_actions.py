import asyncio
from datetime import date
from types import SimpleNamespace

import server


class AssistantActions:
    def __init__(self):
        self.record = None

    async def insert_one(self, document):
        self.record = dict(document)

    async def find_one_and_update(self, query, update, **kwargs):
        if not self.record or self.record["id"] != query["id"]:
            return None
        return {**self.record, **update["$set"]}

    async def update_one(self, query, update):
        self.record.update(update["$set"])
        return SimpleNamespace(matched_count=1)


def test_assistant_can_create_stock_product_with_defaults_and_confirmation(monkeypatch):
    actions = AssistantActions()
    monkeypatch.setattr(server, "db", SimpleNamespace(assistant_actions=actions))
    monkeypatch.setenv("ADMIN_EMAIL", "owner@example.test")
    monkeypatch.setattr(server, "find_stock_by_identity", async_return_none)
    created = []

    async def add_stock(body, user):
        created.append((body, user))
        return {"id": "stock-1", "product": body.product, "size": body.size}

    async def no_audit(*args, **kwargs):
        return None

    monkeypatch.setattr(server, "add_stock", add_stock)
    monkeypatch.setattr(server, "log_audit", no_audit)
    user = {
        "id": "owner-1",
        "email": "owner@example.test",
        "role": "owner",
        "_active_company_id": server.DEFAULT_COMPANY_ID,
    }

    async def execute():
        proposal = await server.propose_assistant_action(
            "create_stock",
            {"product": "Foam Plus", "size": "910x100"},
            "session-1",
            user,
        )
        result = await server.assistant_confirm_action(proposal["action_id"], user)
        return result

    result = asyncio.run(execute())

    assert actions.record["payload"]["opening"] == 0
    assert actions.record["payload"]["threshold"] == 5
    assert created[0][0].product == "Foam Plus"
    assert created[0][0].size == "910x100"
    assert created[0][1] == user
    assert result["result"]["id"] == "stock-1"


async def async_return_none(*_args, **_kwargs):
    return None


def test_assistant_parses_streamed_ollama_text_and_tool_call():
    class FakeResponse:
        async def aiter_lines(self):
            for line in (
                'data: {"choices":[{"delta":{"content":"Ho trovato "}}]}',
                'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call-1","type":"function","function":{"name":"show_erp_record","arguments":"{\\"resource\\":"}}]}}]}',
                'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"\\"expense\\"}"}}]}}]}',
                "data: [DONE]",
            ):
                yield line

    async def read_events():
        return [event async for event in server._ollama_stream_events(FakeResponse())]

    events = asyncio.run(read_events())

    assert events[0] == {"type": "delta", "content": "Ho trovato "}
    assert events[1]["type"] == "tool_calls"
    assert events[1]["tool_calls"][0]["id"] == "call-1"
    assert events[1]["tool_calls"][0]["function"]["name"] == "show_erp_record"
    assert events[1]["tool_calls"][0]["function"]["arguments"] == {"resource": "expense"}


def test_local_assistant_prepare_returns_authorized_context_and_tools(monkeypatch):
    class Sessions:
        def __init__(self):
            self.items = {}

        async def find_one(self, query, *_args, **_kwargs):
            return self.items.get(query.get("id"))

        async def insert_one(self, document):
            self.items[document["id"]] = dict(document)

    class Messages:
        def __init__(self):
            self.items = []

        def find(self, *_args, **_kwargs):
            class Cursor:
                def sort(self, *_args, **_kwargs):
                    return self

                async def to_list(self, _limit):
                    return []

            return Cursor()

        async def insert_one(self, document):
            self.items.append(dict(document))

    sessions = Sessions()
    messages = Messages()
    monkeypatch.setattr(
        server, "db", SimpleNamespace(assistant_sessions=sessions, assistant_messages=messages),
    )
    monkeypatch.setattr(server, "require_global_owner", lambda _user: None)

    user = {"id": "owner-1"}

    result = asyncio.run(server.assistant_local_prepare(
        server.AssistantLocalPrepareIn(message="Ciao", voice_mode=True),
        user,
    ))

    assert result["messages"][-1] == {"role": "user", "content": "Ciao"}
    assert "strumenti ERP" in result["messages"][0]["content"]
    assert "Africa/Johannesburg" in result["messages"][0]["content"]
    assert result["tools"] == server.DATA_TOOLS + server.ACTION_TOOLS
    assert messages.items[0]["role"] == "user"
    assert sessions.items[result["session_id"]]["user_id"] == user["id"]


def test_local_assistant_rejects_tools_outside_allowlist(monkeypatch):
    class Sessions:
        async def find_one(self, *_args, **_kwargs):
            return {"id": "session-1"}

    monkeypatch.setattr(server, "db", SimpleNamespace(assistant_sessions=Sessions()))
    monkeypatch.setattr(server, "require_global_owner", lambda _user: None)

    async def call():
        try:
            await server.assistant_local_tool(
                server.AssistantLocalToolIn(
                    session_id="session-1",
                    name="web_search",
                    arguments={"query": "anything"},
                ),
                {"id": "owner-1"},
            )
        except server.HTTPException as error:
            return error.status_code
        return None

    assert asyncio.run(call()) == 400


def test_local_assistant_fast_route_combines_prepare_and_tool(monkeypatch):
    calls = []

    async def prepare(body, user):
        calls.append(("prepare", body.message, user["id"]))
        return {"session_id": "session-1"}

    async def tool(body, user):
        calls.append(("tool", body.session_id, body.name, body.arguments, user["id"]))
        return {"result": {"stock": []}, "events": []}

    monkeypatch.setattr(server, "assistant_local_prepare", prepare)
    monkeypatch.setattr(server, "assistant_local_tool", tool)

    result = asyncio.run(server.assistant_local_fast(
        server.AssistantLocalFastIn(
            message="mostra stock foam 910x100",
            name="search_stock",
            arguments={"query": "foam 910x100"},
        ),
        {"id": "owner-1"},
    ))

    assert result == {
        "session_id": "session-1",
        "result": {"stock": []},
        "events": [],
    }
    assert calls == [
        ("prepare", "mostra stock foam 910x100", "owner-1"),
        ("tool", "session-1", "search_stock", {"query": "foam 910x100"}, "owner-1"),
    ]


def test_assistant_stock_movement_does_not_require_user_reason(monkeypatch):
    actions = AssistantActions()

    class Stock:
        async def find_one(self, *_args, **_kwargs):
            return {"id": "stock-1", "product": "Foam Plus", "size": "910x100"}

    monkeypatch.setattr(
        server,
        "db",
        SimpleNamespace(assistant_actions=actions, stock=Stock()),
    )
    user = {"id": "owner-1", "_active_company_id": server.DEFAULT_COMPANY_ID}

    async def propose():
        return await server.propose_assistant_action(
            "stock_movement",
            {
                "stock_id": "stock-1",
                "type": "adjustment_in",
                "quantity": 3,
            },
            "session-1",
            user,
        )

    asyncio.run(propose())

    assert actions.record["payload"]["reason"] == "User-requested stock quantity adjustment"
    assert actions.record["payload"]["quantity"] == 3


def test_assistant_price_lookup_returns_both_zones(monkeypatch):
    calls = []

    async def resolve_price(zone, category, size):
        calls.append((zone, category, size))
        return {"found": True, "price": zone * 100}

    monkeypatch.setattr(server, "resolve_price", resolve_price)

    result = asyncio.run(server.assistant_data_tool(
        "get_prices_both_zones",
        {"category": "Foam", "size": "910x100"},
        {"id": "owner-1"},
    ))

    assert calls == [(1, "Foam", "910x100"), (2, "Foam", "910x100")]
    assert result["zone_1"]["price"] == 100
    assert result["zone_2"]["price"] == 200


def test_assistant_show_record_returns_latest_expense(monkeypatch):
    async def listall(collection, filters=None, sort=None, limit=None):
        assert collection == "expenses"
        assert filters == {"voided": {"$ne": True}, "archived": {"$ne": True}}
        assert sort == ("date", -1)
        assert limit == 1
        return [{"id": "expense-2", "date": "2025-03-02", "description": "Fuel", "amount": 500}]

    monkeypatch.setattr(server, "listall", listall)

    result = asyncio.run(server.assistant_data_tool(
        "show_erp_record",
        {"resource": "expense"},
        {"id": "owner-1"},
    ))

    assert result["record"]["resource"] == "expense"
    assert result["record"]["record"]["description"] == "Fuel"
    assert result["record"]["record"]["amount"] == 500


def test_assistant_show_record_returns_latest_order_and_grv(monkeypatch):
    records = {
        "orders": {"id": "order-2", "reference": "ORD-2", "customer_name": "Customer"},
        "grvs": {"id": "grv-2", "grv_number": "GRV-2", "supplier_name": "Supplier", "items": []},
    }

    async def listall(collection, filters=None, sort=None, limit=None):
        assert sort == ("created_at", -1)
        assert limit == 1
        if collection == "grvs":
            assert filters == {"archived": {"$ne": True}}
        return [records[collection]]

    monkeypatch.setattr(server, "listall", listall)
    user = {"id": "owner-1", "_active_company_id": server.DEFAULT_COMPANY_ID}

    async def show(resource):
        return await server.assistant_data_tool(
            "show_erp_record", {"resource": resource}, user,
        )

    for resource, expected_id in (("order", "order-2"), ("grv", "grv-2")):
        result = asyncio.run(show(resource))
        assert result["record"]["resource"] == resource
        assert result["record"]["record"]["id"] == expected_id


def test_assistant_show_record_returns_latest_invoice_details(monkeypatch):
    latest = {"id": "invoice-2", "number": "INV-2", "status": "issued"}
    full_invoice = {**latest, "items": [{"category": "Foam", "qty": 2}]}
    original_tool = server.assistant_data_tool

    async def listall(collection, filters=None, sort=None, limit=None):
        assert collection == "invoices"
        assert sort == ("created_at", -1)
        return [latest, {"id": "invoice-1"}]

    async def assistant_data_tool(name, arguments, user):
        if name == "get_invoice":
            assert arguments["invoice_id"] == "invoice-2"
            return {"invoice": full_invoice}
        return await original_tool(name, arguments, user)

    monkeypatch.setattr(server, "listall", listall)
    monkeypatch.setattr(server, "derive_status", lambda _invoice: "issued")
    monkeypatch.setattr(server, "assistant_data_tool", assistant_data_tool)

    result = asyncio.run(original_tool(
        "show_erp_record", {"resource": "invoice"}, {"id": "owner-1"},
    ))

    assert result["record"]["resource"] == "invoice"
    assert result["record"]["record"]["number"] == "INV-2"
    assert result["record"]["record"]["items"][0]["category"] == "Foam"


def test_assistant_show_all_expenses_and_invoices_for_today(monkeypatch):
    monkeypatch.setattr(server, "today_str", lambda: "2025-03-05")

    async def daily_records(collection, selected_date, conditions=None, sort_field="date"):
        assert selected_date == "2025-03-05"
        if collection == "expenses":
            assert conditions["voided"] == {"$ne": True}
            return [{"id": "expense-1", "description": "Fuel", "amount": 100}]
        return [
            {"id": "invoice-1", "number": "INV-1", "status": "issued", "total": 500},
            {"id": "invoice-2", "number": "INV-2", "status": "void", "total": 200},
            {"id": "quote-1", "document_type": "quotation", "status": "draft", "total": 300},
        ]

    monkeypatch.setattr(server, "daily_report_records", daily_records)
    monkeypatch.setattr(server, "derive_status", lambda invoice: invoice.get("status", "issued"))

    async def show(resource):
        return await server.assistant_data_tool(
            "show_erp_record", {"resource": resource}, {"id": "owner-1"},
        )

    expenses = asyncio.run(show("expenses_today"))["record"]["record"]
    invoices = asyncio.run(show("invoices_today"))["record"]["record"]

    assert expenses["records"][0]["description"] == "Fuel"
    assert expenses["total_amount"] == 100
    assert [invoice["number"] for invoice in invoices["records"]] == ["INV-1"]
    assert invoices["total_amount"] == 500


def test_assistant_show_today_and_latest_payments(monkeypatch):
    payment = {
        "id": "payment-1",
        "date": "2025-03-05",
        "created_at": "2025-03-05T12:00:00",
        "amount": 250,
        "method": "Cash",
        "invoice_number": "INV-1",
        "customer_name": "Customer",
    }
    monkeypatch.setattr(server, "today_str", lambda: "2025-03-05")
    period_calls = []

    async def payment_records(start, end, conditions):
        period_calls.append((start.isoformat(), end.isoformat(), conditions))
        return [payment]

    async def listall(collection, filters=None, sort=None, limit=None):
        assert collection == "payments"
        assert filters["reversed"] == {"$ne": True}
        assert sort == ("created_at", -1)
        assert limit == 1
        return [payment]

    monkeypatch.setattr(server, "payment_summary_records_for_period", payment_records)
    monkeypatch.setattr(server, "listall", listall)

    async def show(resource):
        return await server.assistant_data_tool(
            "show_erp_record", {"resource": resource}, {"id": "owner-1"},
        )

    today_payments = asyncio.run(show("payments_today"))["record"]["record"]
    latest_payment = asyncio.run(show("latest_payment"))["record"]["record"]

    assert period_calls[0][:2] == ("2025-03-05", "2025-03-05")
    assert today_payments["records"][0]["invoice_number"] == "INV-1"
    assert latest_payment["records"][0]["amount"] == 250


def test_assistant_show_salary_defaults_to_current_work_week_and_employee(monkeypatch):
    monkeypatch.setattr(server, "local_today", lambda: date(2025, 3, 5))
    calls = []

    async def salary_report(start, end, *, include_monthly_salaries=False):
        calls.append((start, end, include_monthly_salaries))
        return {"employees": [
            {"employee_id": "employee-1", "name": "Mario Rossi", "gross_salary": 900, "net_salary": 850},
            {"employee_id": "employee-2", "name": "Maria Rossi", "gross_salary": 700, "net_salary": 650},
        ]}

    monkeypatch.setattr(server, "salary_report", salary_report)

    result = asyncio.run(server.assistant_data_tool(
        "show_erp_record",
        {"resource": "employee_salary", "employee_name": "Mario Rossi"},
        {"id": "owner-1"},
    ))

    assert calls == [("2025-03-03", "2025-03-08", True)]
    assert result["record"]["record"]["employee_id"] == "employee-1"
    assert result["record"]["record"]["net_salary"] == 850
