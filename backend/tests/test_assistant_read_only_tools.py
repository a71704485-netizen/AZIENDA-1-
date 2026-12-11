import unittest
from assistant_tools import assistant_tools_for_user, validate_assistant_tool_call

class AssistantToolTests(unittest.TestCase):
    def test_worker_scope(self):
        worker={"is_worker":True,"worker_allowed_sections":["express-client-payments"]}
        names={t["function"]["name"] for t in assistant_tools_for_user(worker,True)}
        self.assertEqual(names,{"search_customers","search_payments","search_invoices"})
        with self.assertRaises(ValueError):
            validate_assistant_tool_call(worker,True,"search_invoices",{"query":"x","invoice_type":"standard"})
    def test_stock_only(self):
        names={t["function"]["name"] for t in assistant_tools_for_user({"is_worker":True,"worker_stock_only":True,"worker_allowed_sections":[]},True)}
        self.assertEqual(names,{"search_stock"})
    def test_reject_unregistered_arguments(self):
        worker={"is_worker":True,"worker_allowed_sections":["expenses"]}
        with self.assertRaises(ValueError):
            validate_assistant_tool_call(worker,True,"search_expenses",{"query":"fuel","company_id":"other"})
