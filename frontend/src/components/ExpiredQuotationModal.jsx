import { useEffect, useState } from "react";
import { Btn, Modal } from "@/components/common";
import { formatQuotationDate } from "@/lib/quotationMath.mjs";

export function ExpiredQuotationModal({
  open,
  validUntil,
  onProceed,
  onChangeDate,
  onClose,
}) {
  const [canChoose, setCanChoose] = useState(false);

  useEffect(() => {
    if (!open) {
      setCanChoose(false);
      return undefined;
    }

    setCanChoose(false);
    const timer = window.setTimeout(() => setCanChoose(true), 2500);
    return () => window.clearTimeout(timer);
  }, [open]);

  const closeWhenReady = () => {
    if (canChoose) onClose();
  };

  return (
    <Modal open={open} onClose={closeWhenReady} title="Quotation validity date passed">
      <div className="space-y-4" data-testid="expired-quotation-modal">
        <p className="text-sm text-slate-700">
          NOTE: The quotation&apos;s validity date ({formatQuotationDate(validUntil) || validUntil || "unknown"}) has passed.
          Do you still want to download the PDF?
        </p>
        {!canChoose && <p className="text-sm text-slate-500" role="status">Please wait 2.5 seconds before choosing.</p>}
        <div className="flex flex-wrap justify-end gap-2">
          <Btn
            variant="outline"
            disabled={!canChoose}
            onClick={() => canChoose && onChangeDate()}
            data-testid="expired-quotation-change-date"
          >No, change validity date</Btn>
          <Btn
            disabled={!canChoose}
            onClick={() => canChoose && onProceed()}
            data-testid="expired-quotation-proceed"
          >Yes, download PDF</Btn>
        </div>
      </div>
    </Modal>
  );
}
