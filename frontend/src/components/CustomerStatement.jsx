import { useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import { ArrowLeft, Download, Printer, Search, Users } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { today } from "@/lib/format";
import { useAuth } from "@/context/AuthContext";
import { companyDisplayName } from "@/lib/company";
import { COMPANY } from "@/components/InvoiceDocument";
import { Btn, Empty, Input, Modal, Select } from "@/components/common";
import {
  STATEMENT_PERIODS,
  statementAddressLines,
  statementCompanyLines,
  statementDate,
  statementMoney,
  statementPeriodText,
} from "@/lib/customerStatement.mjs";

const PAGE_SIZE = 50;

const resolveCompany = (raw = {}) => {
  const name = companyDisplayName(raw.name || COMPANY.name);
  const isSuperIqFoam = /super/i.test(name) && /iq\s*[- ]?foam/i.test(name);
  return {
    name,
    address: raw.address || (isSuperIqFoam ? COMPANY.address.join(", ") : ""),
    telephone: raw.telephone || (isSuperIqFoam ? COMPANY.phones : ""),
    email: raw.email || "",
    tax_number: raw.tax_number || "",
  };
};

function CustomerPicker({ companyId, onSelect }) {
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [page, setPage] = useState(1);
  const [result, setResult] = useState({ items: [], total: 0 });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebounced(query.trim());
      setPage(1);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api.getUncached("/customers", { page, page_size: PAGE_SIZE, q: debounced, active_filter: "all" })
      .then((data) => { if (active) setResult(data); })
      .catch((error) => { if (active) toast.error(apiError(error)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [page, debounced, companyId]);

  const pageCount = Math.max(1, Math.ceil(result.total / PAGE_SIZE));

  return (
    <div className="space-y-3" data-testid="statement-customer-picker">
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
        <input
          autoFocus
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search by name, client number, phone, email or city..."
          aria-label="Search customers"
          data-testid="statement-customer-search"
          className="w-full rounded-md border border-input bg-white/90 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
        />
      </div>
      <div className="max-h-[55vh] overflow-y-auto rounded-lg border border-border">
        {loading ? (
          <p className="p-6 text-sm text-slate-400" role="status">Loading customers...</p>
        ) : result.items.length === 0 ? (
          <Empty
            icon={Users}
            title="No customers found"
            hint={debounced ? "Try a different name or client number." : "There are no customers in this company yet."}
          />
        ) : (
          <ul className="divide-y divide-border/60">
            {result.items.map((customer) => (
              <li
                key={customer.id}
                className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-slate-50"
                data-testid={`statement-customer-${customer.id}`}
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-slate-800">{customer.name}</p>
                  <p className="truncate text-xs text-slate-500">
                    {[customer.client_number && `#${customer.client_number}`, customer.phone, customer.city]
                      .filter(Boolean).join(" · ") || "No contact details"}
                  </p>
                </div>
                <Btn variant="outline" className="shrink-0 !py-1.5" onClick={() => onSelect(customer)} data-testid={`select-statement-customer-${customer.id}`}>
                  Select
                </Btn>
              </li>
            ))}
          </ul>
        )}
      </div>
      {result.total > PAGE_SIZE && (
        <div className="flex items-center justify-between gap-2 text-sm text-slate-500">
          <span>{result.total.toLocaleString()} customers</span>
          <div className="flex items-center gap-2">
            <Btn variant="outline" disabled={loading || page <= 1} onClick={() => setPage((current) => current - 1)}>Previous</Btn>
            <span>Page {page} of {pageCount}</span>
            <Btn variant="outline" disabled={loading || page >= pageCount} onClick={() => setPage((current) => current + 1)}>Next</Btn>
          </div>
        </div>
      )}
    </div>
  );
}

function StatementDocument({ statement, company }) {
  const { summary, customer, transactions } = statement;
  const closing = Number(summary.closing_balance) || 0;
  const customerLines = [
    ...statementAddressLines(customer),
    customer.phone && `Tel: ${customer.phone}`,
    customer.email,
  ].filter(Boolean);
  const summaryCells = [
    ["Opening balance", summary.opening_balance],
    ["Total invoices", summary.total_invoices],
    ["Payments received", summary.total_payments],
    ["Closing balance", closing],
  ];
  return (
    <div className="rounded-lg border border-border bg-white text-slate-800" data-testid="customer-statement-document">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-t-lg border-b-4 border-yellow-500 bg-slate-900 px-5 py-4">
        <p className="text-lg font-bold text-white">{company.name}</p>
        <p className="text-xl font-bold tracking-wide text-yellow-400">STATEMENT</p>
      </div>
      <div className="space-y-5 p-5">
        <div className="flex flex-col justify-between gap-4 text-sm text-slate-500 sm:flex-row">
          <div className="space-y-0.5">
            {statementCompanyLines(company).map((line) => <p key={line}>{line}</p>)}
          </div>
          <dl className="grid grid-cols-[auto_auto] content-start gap-x-6 gap-y-1 text-sm">
            <dt>Statement date</dt><dd className="text-right font-semibold text-slate-800">{statementDate(statement.generated_on)}</dd>
            <dt>Period</dt><dd className="text-right font-semibold text-slate-800">{statementPeriodText(statement.period)}</dd>
            {customer.client_number && (<><dt>Account no.</dt><dd className="text-right font-semibold text-slate-800">{customer.client_number}</dd></>)}
          </dl>
        </div>
        <div className="border-t border-border pt-3 text-sm text-slate-500">
          <p className="text-[11px] font-bold tracking-wider">STATEMENT FOR</p>
          <p className="my-0.5 text-base font-bold text-slate-900">{customer.name}</p>
          {customerLines.map((line) => <p key={line}>{line}</p>)}
        </div>

        <div className="grid grid-cols-2 overflow-hidden rounded-md border border-border lg:grid-cols-4" data-testid="statement-summary">
          {summaryCells.map(([label, value], index) => (
            <div
              key={label}
              className={`border-border px-4 py-3 ${index > 0 ? "lg:border-l" : ""} ${index % 2 === 1 ? "border-l lg:border-l" : ""} ${index > 1 ? "border-t lg:border-t-0" : ""} ${index === 3 ? "bg-yellow-50" : ""}`}
            >
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{label}</p>
              <p className="mt-1 font-mono text-base font-bold" data-testid={`statement-${label.toLowerCase().replace(/\s+/g, "-")}`}>{statementMoney(value)}</p>
            </div>
          ))}
        </div>
        {summary.other_balance > 0 && (
          <p className="text-xs italic text-slate-500">
            Other balance held on this account (not itemised, not included above): {statementMoney(summary.other_balance)}
          </p>
        )}

        <div className="overflow-x-auto rounded-md border border-border">
          <table className="w-full min-w-[760px] text-sm" data-testid="statement-transactions">
            <thead>
              <tr className="bg-slate-900 text-left text-[11px] tracking-wide text-white">
                <th className="px-3 py-2 font-semibold">DATE</th>
                <th className="px-3 py-2 font-semibold">TYPE</th>
                <th className="px-3 py-2 font-semibold">REFERENCE</th>
                <th className="px-3 py-2 font-semibold">DESCRIPTION</th>
                <th className="px-3 py-2 text-right font-semibold">DEBIT</th>
                <th className="px-3 py-2 text-right font-semibold">CREDIT</th>
                <th className="px-3 py-2 text-right font-semibold">BALANCE</th>
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-border/60 font-semibold">
                <td className="px-3 py-2" />
                <td className="px-3 py-2" />
                <td className="px-3 py-2" />
                <td className="px-3 py-2">Opening balance</td>
                <td className="px-3 py-2" />
                <td className="px-3 py-2" />
                <td className="whitespace-nowrap px-3 py-2 text-right font-mono">{statementMoney(summary.opening_balance)}</td>
              </tr>
              {transactions.map((row, index) => (
                <tr key={`${row.date}-${row.reference}-${index}`} className="border-b border-border/60 odd:bg-slate-50/60">
                  <td className="whitespace-nowrap px-3 py-2">{statementDate(row.date)}</td>
                  <td className="whitespace-nowrap px-3 py-2">{row.type}</td>
                  <td className="whitespace-nowrap px-3 py-2">{row.reference || "—"}</td>
                  <td className="px-3 py-2 text-slate-600">{row.description}</td>
                  <td className="whitespace-nowrap px-3 py-2 text-right font-mono">{row.debit ? statementMoney(row.debit) : ""}</td>
                  <td className="whitespace-nowrap px-3 py-2 text-right font-mono">{row.credit ? statementMoney(row.credit) : ""}</td>
                  <td className="whitespace-nowrap px-3 py-2 text-right font-mono font-semibold">{statementMoney(row.balance)}</td>
                </tr>
              ))}
              {transactions.length === 0 && (
                <tr><td colSpan={7} className="px-3 py-6 text-center text-slate-500" data-testid="statement-no-transactions">No transactions in this period.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="ml-auto flex w-full max-w-sm items-center justify-between gap-4 border-l-4 border-yellow-500 bg-slate-900 px-4 py-3 text-white" data-testid="statement-outstanding">
          <div>
            <p className="text-xs font-bold tracking-wide text-yellow-400">{closing < 0 ? "CLOSING BALANCE (CREDIT)" : "OUTSTANDING BALANCE"}</p>
            <p className="text-[11px] text-slate-300">as at {statementDate(statement.period.end_date)}</p>
          </div>
          <p className="font-mono text-xl font-bold">{statementMoney(closing)}</p>
        </div>
      </div>
    </div>
  );
}

export default function CustomerStatement({ open, onClose }) {
  const { user } = useAuth();
  const companyId = user?.company_id;
  const [customer, setCustomer] = useState(null);
  const [period, setPeriod] = useState("this_month");
  const [customRange, setCustomRange] = useState({ start: "", end: "" });
  const [statement, setStatement] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const request = useRef(0);

  const reset = () => {
    request.current += 1;
    setCustomer(null);
    setStatement(null);
    setError("");
    setLoading(false);
    setPeriod("this_month");
    setCustomRange({ start: "", end: "" });
  };

  useEffect(reset, [companyId]);

  const customRangeReady = Boolean(customRange.start && customRange.end && customRange.end >= customRange.start);

  useEffect(() => {
    if (!open || !customer) return undefined;
    if (period === "custom" && !customRangeReady) {
      setStatement(null);
      return undefined;
    }
    const requestId = ++request.current;
    setLoading(true);
    setError("");
    api.getUncached(`/customers/${customer.id}/statement`, {
      period,
      ...(period === "custom" ? { start_date: customRange.start, end_date: customRange.end } : {}),
    }).then((data) => {
      if (request.current === requestId) setStatement(data);
    }).catch((failure) => {
      if (request.current !== requestId) return;
      setStatement(null);
      setError(apiError(failure));
    }).finally(() => {
      if (request.current === requestId) setLoading(false);
    });
    return () => { request.current += 1; };
  }, [open, customer, period, customRange.start, customRange.end, customRangeReady, companyId, reloadKey]);

  const outputReady = Boolean(statement) && !loading && !busy && statement.period.key === period;
  const company = useMemo(() => resolveCompany(statement?.company), [statement]);

  const choosePeriod = (value) => {
    setPeriod(value);
    if (value === "custom" && !customRange.start && statement) {
      setCustomRange({ start: statement.period.start_date, end: statement.period.end_date });
    } else if (value === "custom" && !customRange.start) {
      setCustomRange({ start: `${today().slice(0, 8)}01`, end: today() });
    }
  };

  const output = async (kind) => {
    if (!outputReady) return;
    setBusy(kind);
    try {
      if (kind === "print") {
        const { printCustomerStatement } = await import("@/lib/customerStatementPrint.mjs");
        await printCustomerStatement(statement, company);
      } else {
        const { downloadCustomerStatementPdf } = await import("@/lib/customerStatementPdf.mjs");
        await downloadCustomerStatementPdf(statement, company);
      }
    } catch (failure) {
      toast.error(apiError(failure));
    } finally {
      setBusy("");
    }
  };

  const close = () => {
    onClose();
    reset();
  };

  return (
    <Modal open={open} onClose={close} title={customer ? "Customer Statement" : "Statements"} wide="xl">
      {!customer ? (
        <CustomerPicker companyId={companyId} onSelect={setCustomer} />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
            <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_auto_auto]">
              <Select label="Statement period" value={period} onChange={(event) => choosePeriod(event.target.value)} data-testid="statement-period">
                {STATEMENT_PERIODS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </Select>
              {period === "custom" && (
                <>
                  <Input label="From" type="date" value={customRange.start} max={customRange.end || undefined} onChange={(event) => setCustomRange({ ...customRange, start: event.target.value })} data-testid="statement-start-date" />
                  <Input label="To" type="date" value={customRange.end} min={customRange.start || undefined} onChange={(event) => setCustomRange({ ...customRange, end: event.target.value })} data-testid="statement-end-date" />
                </>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              <Btn variant="ghost" onClick={reset} data-testid="statement-change-customer"><ArrowLeft size={15} /> Change customer</Btn>
              <Btn variant="outline" onClick={() => output("print")} disabled={!outputReady} data-testid="statement-print"><Printer size={15} /> PRINT</Btn>
              <Btn onClick={() => output("pdf")} disabled={!outputReady} data-testid="statement-download-pdf"><Download size={15} /> {busy === "pdf" ? "PREPARING..." : "DOWNLOAD PDF"}</Btn>
            </div>
          </div>

          {period === "custom" && !customRangeReady && (
            <p className="text-sm text-slate-500">Choose a start date and an end date on or after it to generate the statement.</p>
          )}
          {error && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-red-50 p-4 text-sm text-red-700" role="alert">
              <span>{error}</span>
              <Btn variant="outline" onClick={() => setReloadKey((current) => current + 1)} data-testid="statement-retry">Retry</Btn>
            </div>
          )}
          {loading && !statement && <p className="p-6 text-sm text-slate-400" role="status">Generating statement...</p>}
          {statement && (
            <div className={loading ? "opacity-60 transition-opacity" : ""}>
              {statement.warnings?.length > 0 && (
                <p className="mb-3 rounded-md bg-amber-50 p-3 text-xs text-amber-800" role="note">{statement.warnings.join(" ")}</p>
              )}
              <StatementDocument statement={statement} company={company} />
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
