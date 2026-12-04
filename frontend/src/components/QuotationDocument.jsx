import { forwardRef } from "react";
import { MapPin, Phone } from "lucide-react";
import { COMPANY } from "@/components/InvoiceDocument";
import { fmtMoney } from "@/lib/format";
import { formatQuotationDate, quotationValidUntil } from "@/lib/quotationMath.mjs";

const BLUE = "#0b3f7d";
const NAVY = "#082957";

function DetailLine({ label, value }) {
  return (
    <div className="flex min-h-[28px] items-end gap-2 border-b border-slate-300 px-1 pb-1">
      <span className="w-[72px] shrink-0 text-[13px]">{label}</span>
      <span className="min-w-0 flex-1 truncate text-[13px]">{value || ""}</span>
    </div>
  );
}

export const QuotationDocument = forwardRef(function QuotationDocument({
  inv = {},
  totals = {},
  customer = {},
  settings = {},
  profileName = "SUPERIQFOAM",
}, ref) {
  const isSuperIqFoam = profileName === "SUPERIQFOAM";
  const brandName = profileName === "SUPERIQFOAM"
    ? "SUPER IQ FOAM"
    : profileName.replace(/^IQFOAM /, "IQ FOAM ");
  const companyAddress = settings.address || (isSuperIqFoam ? COMPANY.address.join(", ") : "");
  const addressParts = companyAddress.split(/\n|,\s*/).filter(Boolean);
  const addressLines = [];
  for (let index = 0; index < addressParts.length; index += 2) {
    addressLines.push(addressParts.slice(index, index + 2).join(", "));
  }
  const companyTelephone = settings.telephone || (isSuperIqFoam ? COMPANY.phones : "");
  const rows = (inv.items || []).filter((item) =>
    item.category || item.size || item.description?.trim(),
  );
  const vatRate = Number(inv.tax_rate) || 15;
  const itemsSubtotal = Number(totals.subtotal) || 0;
  const discount = Number(inv.discount) || 0;
  const deliveryFee = Number(inv.delivery_fee) || 0;
  const otherCharges = Number(inv.extra_charges) || 0;
  const validUntil = inv.due_date || quotationValidUntil(inv.date);
  const formattedValidUntil = formatQuotationDate(validUntil);

  return (
    <div
      ref={ref}
      className="invoice-document bg-white text-slate-950"
      style={{
        boxSizing: "border-box",
        width: 794,
        minHeight: 1123,
        overflow: "hidden",
        fontFamily: "Arial, sans-serif",
        fontSize: 14,
        lineHeight: 1.35,
      }}
      data-testid="invoice-document"
      data-document-type="quotation"
    >
      <header className="relative h-[148px] overflow-hidden">
        <svg
          className="absolute inset-0 h-full w-full"
          viewBox="0 0 794 148"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path d="M0 143H518L597 0H794V143H0Z" fill="#0756ad" />
          <path d="M0 146H530L619 0H794V135Q700 151 620 145H0Z" fill="white" />
          <path d="M546 143 627 0H794V135Q711 151 630 145Z" fill={NAVY} />
        </svg>
        <div className="absolute left-[53px] top-[15px] w-[380px]">
          <svg width="300" height="27" viewBox="0 0 300 27" aria-hidden="true">
            <path d="M5 24C73 -2 220 -2 294 24" fill="none" stroke="#0756ad" strokeWidth="7" />
          </svg>
          <p
            className="mt-[-3px] whitespace-nowrap font-black leading-none tracking-[-2px] text-slate-950"
            style={{ fontSize: brandName.length > 18 ? 25 : 38 }}
          >
            {brandName}
          </p>
          {profileName !== "IMRAAN PLASTICS" && <div className="mt-2 flex items-center gap-3 text-[12px] font-bold tracking-[0.32em] text-slate-800">
            <span className="h-[2px] w-[50px] bg-[#0756ad]" />
            QUALITY <span className="text-[#0756ad]">•</span> COMFORT
            <span className="h-[2px] w-[50px] bg-[#0756ad]" />
          </div>}
        </div>
      </header>

      <main className="px-[21px] pb-[34px]">
        <section className="grid grid-cols-[1fr_280px] gap-5 pt-[13px]">
          <div className="space-y-1 text-[14px] leading-[1.4]">
            <div className="flex items-start gap-3">
              <MapPin size={17} className="mt-0.5 shrink-0 text-[#0756ad]" />
              <div>
                <p className="font-bold text-slate-900">{profileName}</p>
                {addressLines.map((line, index) => <p key={`${line}-${index}`}>{line}</p>)}
              </div>
            </div>
            {companyTelephone && <p className="flex items-center gap-3"><Phone size={16} className="shrink-0 text-[#0756ad]" />{companyTelephone}</p>}
          </div>

          <div>
            <div
              className="rounded-[11px] px-3 py-1 text-center text-[34px] font-extrabold leading-tight text-white"
              style={{ backgroundColor: NAVY }}
            >
              QUOTATION
            </div>
            <div className="mt-3 text-[14px]">
              {[
                ["Quotation No:", inv.number || "DRAFT"],
                ["Date:", formatQuotationDate(inv.date)],
                ["Valid Until:", formattedValidUntil],
              ].map(([label, value]) => (
                <div key={label} className="flex justify-between gap-2 border-b border-slate-300 px-2 py-1">
                  <span className="font-bold">{label}</span>
                  <span>{value || "—"}</span>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mt-[21px] grid grid-cols-[335px_1fr] gap-5">
          <div>
            <h2 className="rounded-md px-2.5 py-1 text-[16px] font-bold leading-tight text-white" style={{ backgroundColor: BLUE }}>
              Client Details
            </h2>
            <div className="mt-2 space-y-1">
              <DetailLine label="Name:" value={inv.customer_name} />
              <DetailLine label="Contact:" value={inv.customer_phone || customer.phone} />
              <DetailLine label="Email:" value={customer.email} />
              <DetailLine label="Address:" value={[customer.address, customer.city || inv.customer_city].filter(Boolean).join(", ")} />
            </div>
          </div>
        </section>

        <p className="mt-[24px] px-4 text-[14px]">
          Thank you for your enquiry. We are pleased to provide you with the following quotation:
        </p>

        <table className="mt-[16px] w-full table-fixed border-collapse border border-slate-400 text-[13px]" data-testid="quotation-items-table">
          <colgroup>
            {["6.5%", "28.5%", "19%", "13%", "16.5%", "16.5%"].map((width, index) => <col key={`${width}-${index}`} style={{ width }} />)}
          </colgroup>
          <thead>
            <tr className="text-left text-white" style={{ backgroundColor: BLUE, color: "#fff" }}>
              {["No.", "Description", "Size / Specification", "Quantity", "Unit Price (ZAR)", "Total (ZAR)"].map((heading, index) => (
                <th key={heading} className={`border border-white/40 px-2 py-[10px] font-bold ${index > 2 ? "text-center" : ""}`}>
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((item, index) => {
              const quantity = Number(item.qty) || 0;
              const unitPrice = Number(item.unit_price) || 0;
              return (
                <tr key={item.id || index} className="border-t border-slate-300 even:bg-slate-50" style={{ breakInside: "avoid", pageBreakInside: "avoid" }}>
                  <td className="border border-slate-300 px-2 py-[7px] text-center">{index + 1}</td>
                  <td className="border border-slate-300 px-2 py-[7px]">{item.description || item.category}</td>
                  <td className="border border-slate-300 px-2 py-[7px] text-center">{item.size || "—"}</td>
                  <td className="border border-slate-300 px-2 py-[7px] text-center">{quantity}</td>
                  <td className="border border-slate-300 px-2 py-[7px] text-center tabular-nums">{fmtMoney(unitPrice)}</td>
                  <td className="border border-slate-300 px-2 py-[7px] text-center tabular-nums">{fmtMoney(quantity * unitPrice)}</td>
                </tr>
              );
            })}
            {!rows.length && <tr><td colSpan={6} className="border border-slate-300 px-3 py-5 text-center text-slate-500">No items added</td></tr>}
          </tbody>
        </table>

        <section className="mt-[15px] flex justify-end">
          <div className="w-[307px] border border-slate-300 text-[14px]">
            <div className="flex justify-between border-b border-slate-300">
              <span className="w-[60%] bg-slate-100 px-3 py-[6px] font-bold">Subtotal</span>
              <span className="px-3 py-[6px] tabular-nums">{fmtMoney(itemsSubtotal)}</span>
            </div>
            {discount > 0 && <div className="flex justify-between border-b border-slate-300">
              <span className="w-[60%] bg-slate-100 px-3 py-[6px] font-bold">Discount</span><span className="px-3 py-[6px] tabular-nums">−{fmtMoney(discount)}</span>
            </div>}
            {deliveryFee > 0 && <div className="flex justify-between border-b border-slate-300">
              <span className="w-[60%] bg-slate-100 px-3 py-[6px] font-bold">Delivery Fee</span><span className="px-3 py-[6px] tabular-nums">{fmtMoney(deliveryFee)}</span>
            </div>}
            {otherCharges > 0 && <div className="flex justify-between border-b border-slate-300">
              <span className="w-[60%] bg-slate-100 px-3 py-[6px] font-bold">Other Charges</span><span className="px-3 py-[6px] tabular-nums">{fmtMoney(otherCharges)}</span>
            </div>}
            {inv.tax_enabled && <div className="flex justify-between border-b border-slate-300">
              <span className="w-[60%] bg-slate-100 px-3 py-[6px] font-bold">VAT ({vatRate}%)</span>
              <span className="px-3 py-[6px] tabular-nums">{fmtMoney(totals.tax)}</span>
            </div>}
            <div className="flex justify-between font-bold text-white" style={{ backgroundColor: BLUE }}>
              <span className="w-[60%] px-3 py-[7px]">Total Amount</span>
              <span className="px-3 py-[7px] tabular-nums">{fmtMoney(totals.total)}</span>
            </div>
          </div>
        </section>

        <section className="mt-[21px] grid grid-cols-[1fr_280px] gap-8">
          <div>
            <h2 className="max-w-[343px] rounded-md px-2.5 py-1 text-[16px] font-bold leading-tight text-white" style={{ backgroundColor: BLUE }}>
              Terms &amp; Conditions
            </h2>
            <ul className="mt-6 space-y-1 text-[13px] leading-[1.4]">
              <li className="flex gap-2"><span className="font-bold text-[#0756ad]">•</span><span>This quotation is valid until {formattedValidUntil || "—"}.</span></li>
              <li className="flex gap-2"><span className="font-bold text-[#0756ad]">•</span><span>Payment terms: {inv.payment_terms || "Due on delivery"} from date of invoice.</span></li>
              <li className="flex gap-2"><span className="font-bold text-[#0756ad]">•</span><span>Delivery: To be confirmed.</span></li>
              <li className="flex gap-2"><span className="font-bold text-[#0756ad]">•</span><span>Any changes to the quotation may affect the price and delivery time.</span></li>
            </ul>
          </div>
          <div className="mt-[92px] text-center text-[13px]">
            <div className="border-b border-slate-700" />
            <p className="mt-2 font-bold">Authorized Signature</p>
            <p className="italic">{profileName}</p>
          </div>
        </section>
      </main>
    </div>
  );
});