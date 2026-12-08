import { buildPdfSnapshotLayout, getPdfImageLayout, getPrintPageScale } from "./pdf-layout.mjs";

export async function elementToPdf(el, filename = "document.pdf") {
  if (!el) throw new Error("PDF target is not ready yet.");

  const { cloneWidth, wrapperWidth } = buildPdfSnapshotLayout({
    scrollWidth: el.scrollWidth || 0,
    offsetWidth: el.offsetWidth || 0,
  });

  const clone = el.cloneNode(true);
  clone.style.position = "fixed";
  clone.style.left = "0";
  clone.style.top = "0";
  clone.style.width = `${cloneWidth}px`;
  clone.style.minWidth = `${cloneWidth}px`;
  clone.style.maxWidth = "none";
  clone.style.zIndex = "2147483647";
  clone.style.visibility = "visible";
  clone.style.opacity = "1";
  clone.style.background = "#ffffff";
  clone.style.pointerEvents = "none";
  clone.style.overflow = "visible";

  clone.querySelectorAll(".no-print").forEach((node) => {
    node.style.display = "none";
  });

  const wrapper = document.createElement("div");
  wrapper.style.position = "absolute";
  wrapper.style.left = "-99999px";
  wrapper.style.top = "0";
  wrapper.style.width = `${wrapperWidth}px`;
  wrapper.style.pointerEvents = "none";
  wrapper.appendChild(clone);
  document.body.appendChild(wrapper);

  try {
    const [{ default: html2canvas }, { jsPDF }] = await Promise.all([
      import("html2canvas-pro"),
      import("jspdf"),
    ]);
    const canvas = await html2canvas(clone, {
      scale: 2,
      backgroundColor: "#ffffff",
      useCORS: true,
      logging: false,
      width: clone.scrollWidth || clone.offsetWidth || 794,
      height: clone.scrollHeight || clone.offsetHeight || 1200,
      scrollX: 0,
      scrollY: 0,
      windowWidth: Math.max(document.documentElement.clientWidth, window.innerWidth || 1200),
      windowHeight: Math.max(document.documentElement.clientHeight, window.innerHeight || 1200),
    });

    const pdf = new jsPDF({ unit: "mm", format: "a4" });
    const pageWidth = 210;
    const pageHeight = 297;
    const imageLayout = getPdfImageLayout(canvas.width, canvas.height, pageWidth, pageHeight);
    const img = canvas.toDataURL("image/png");

    pdf.addImage(img, "PNG", imageLayout.x, 0, imageLayout.width, imageLayout.height);
    for (let page = 1; page < imageLayout.pageCount; page += 1) {
      pdf.addPage();
      pdf.addImage(img, "PNG", 0, -page * pageHeight, pageWidth, imageLayout.height);
    }

    pdf.save(filename);
  } finally {
    wrapper.remove();
  }
}


export async function elementsToPdf(elements, filename = "invoices.pdf") {
  const documents = elements.filter(Boolean);
  if (!documents.length) throw new Error("No invoice documents are ready to export.");

  const [{ default: html2canvas }, { jsPDF }] = await Promise.all([
    import("html2canvas-pro"),
    import("jspdf"),
  ]);
  const pdf = new jsPDF({ unit: "mm", format: "a4" });
  let pageCount = 0;

  for (const el of documents) {
    const { cloneWidth, wrapperWidth } = buildPdfSnapshotLayout({
      scrollWidth: el.scrollWidth || 0,
      offsetWidth: el.offsetWidth || 0,
    });
    const clone = el.cloneNode(true);
    Object.assign(clone.style, {
      position: "fixed",
      left: "0",
      top: "0",
      width: `${cloneWidth}px`,
      minWidth: `${cloneWidth}px`,
      maxWidth: "none",
      zIndex: "2147483647",
      visibility: "visible",
      opacity: "1",
      background: "#ffffff",
      pointerEvents: "none",
      overflow: "visible",
    });
    clone.querySelectorAll(".no-print").forEach((node) => {
      node.style.display = "none";
    });

    const wrapper = document.createElement("div");
    Object.assign(wrapper.style, {
      position: "absolute",
      left: "-99999px",
      top: "0",
      width: `${wrapperWidth}px`,
      pointerEvents: "none",
    });
    wrapper.appendChild(clone);
    document.body.appendChild(wrapper);

    try {
      const canvas = await html2canvas(clone, {
        scale: 2,
        backgroundColor: "#ffffff",
        useCORS: true,
        logging: false,
        width: clone.scrollWidth || clone.offsetWidth || 794,
        height: clone.scrollHeight || clone.offsetHeight || 1200,
        scrollX: 0,
        scrollY: 0,
        windowWidth: Math.max(document.documentElement.clientWidth, window.innerWidth || 1200),
        windowHeight: Math.max(document.documentElement.clientHeight, window.innerHeight || 1200),
      });
      const pageWidth = 210;
      const pageHeight = 297;
      const imageLayout = getPdfImageLayout(canvas.width, canvas.height, pageWidth, pageHeight);
      const image = canvas.toDataURL("image/png");

      for (let page = 0; page < imageLayout.pageCount; page += 1) {
        if (pageCount > 0) pdf.addPage();
        pdf.addImage(image, "PNG", page === 0 ? imageLayout.x : 0,
          -page * pageHeight, imageLayout.width, imageLayout.height);
        pageCount += 1;
      }
    } finally {
      wrapper.remove();
    }
  }

  pdf.save(filename);
}

function escapeHtml(value) {
  return String(value || "Document").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function waitForImage(image) {
  if (image.complete) return Promise.resolve();
  return new Promise((resolve) => {
    image.addEventListener("load", resolve, { once: true });
    image.addEventListener("error", resolve, { once: true });
  });
}

async function fitAndPrint(w) {
  await Promise.all([
    w.document.fonts?.ready,
    ...Array.from(w.document.images, waitForImage),
  ]);
  await new Promise((resolve) => {
    w.requestAnimationFrame(() => w.requestAnimationFrame(resolve));
  });

  const pageHeightPx = (297 - 2) * 96 / 25.4;
  for (const page of w.document.querySelectorAll(".print-fit-page")) {
    const content = page.querySelector(".print-fit-content");
    const documentElement = content.firstElementChild;
    const height = documentElement.getBoundingClientRect().height;
    const scale = getPrintPageScale(height);
    const fittedHeight = Math.min(pageHeightPx, height * scale);

    content.style.position = "absolute";
    content.style.top = "0";
    content.style.left = "0";
    content.style.transform = `scale(${scale})`;
    page.style.height = `${Math.ceil(fittedHeight)}px`;
  }

  w.focus();
  w.print();
}

function printDocuments(elements, title) {
  const documents = elements.filter(Boolean);
  if (!documents.length) return false;
  const w = window.open("", "_blank");
  if (!w) return false;
  const safeTitle = escapeHtml(title);
  const pageMarkup = documents.map((element) => (
    `<section class="print-fit-page"><div class="print-fit-content">${element.outerHTML}</div></section>`
  )).join("");
  w.document.write(`<html><head><title>${safeTitle}</title>${document.head.innerHTML}<style>
    @page{size:A4 portrait;margin:0}
    html,body{margin:0!important;padding:0!important;width:210mm;background:#fff!important}
    [data-testid="invoice-document"],[data-testid="delivery-note"]{width:210mm!important;max-width:210mm!important;margin:0!important;box-sizing:border-box!important}
    [data-testid="delivery-note"]{min-height:296mm!important;height:auto!important}
    .print-fit-page{position:relative;width:210mm;margin:0;padding:0;break-inside:avoid;page-break-inside:avoid}
    .print-fit-content{width:210mm;transform-origin:top center}
    .print-fit-page+.print-fit-page{break-before:page;page-break-before:always}
    .no-print{display:none!important}
  </style></head><body>${pageMarkup}</body></html>`);

  w.document.close();
  fitAndPrint(w);
  return true;
}

export function printElement(el, title) {
  return printDocuments([el], title);
}

export function printElements(elements, title) {
  return printDocuments(elements, title);
}
