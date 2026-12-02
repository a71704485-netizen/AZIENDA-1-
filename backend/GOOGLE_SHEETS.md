# Google Sheets integration

The integration is available only in the `superiqfoam` company profile and requires company-owner access. MongoDB remains authoritative.

## Server setup

1. Enable the Google Sheets API for a Google Cloud service account.
2. Provide its complete service-account JSON in the protected backend environment variable `GOOGLE_SHEETS_SERVICE_ACCOUNT_JSON`. Never store this credential in the repository or browser.
3. Share the target spreadsheet with the service-account email shown in the integration settings.
4. Connect the spreadsheet from **Settings → GOOGLE SHEETS INTEGRATION**, then assign a separate worksheet to each category.

The server account needs read/write access to the selected spreadsheet. The application stores only the spreadsheet ID and worksheet selection in the company-scoped MongoDB database.

## Worksheet and import behavior

Use the ERP field names as the first-row headers. Stable `id` values are required, except the derived `outstanding_balance` worksheet, which is keyed by `customer_id`. Unknown columns are reported and are not mapped. JSON-valued fields such as invoice `items` must contain JSON.

Each worksheet import is limited to 5,000 non-empty rows. Every import starts with a preview and requires a separate approval for each record. The preview is short-lived; worksheet headers and source rows are checked again before applying an approval.

- Customer records can be created or updated for non-financial details. Balance fields are never imported.
- Only draft invoices can be created from Sheets. They remain drafts, do not receive invoice numbers, and do not deduct stock.
- Payments can be added only against an existing, issued invoice and are posted through the ERP payment rules with an idempotency key.
- New expenses use the expense authorization rules and an imported stable ID.
- GRVs are created as drafts using the ERP's existing receipt validation; stock is unchanged until the usual GRV confirmation workflow.
- Approved stock quantity differences become auditable, idempotent adjustment movements. Costs and sale prices are not imported.
- Outstanding balances and posted invoice details remain ERP-managed. Their current ERP values can be exported for reference.
- Balance conflicts show the ERP-side invoices and payment records available for the affected customer.

Exports update worksheet cells matched by stable ID and append records that are not already present. They do not delete worksheet rows. Worksheet headers must match supported ERP fields; export refuses duplicate IDs or unsupported headers.
