import { useState } from "react";
import { extractDocumentText, MAX_DOCUMENT_BYTES, MAX_PDF_PAGES } from "./documentText";
import "./App.css";

const API_URL = (
  import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://localhost:5000" : "/api")
).replace(/\/+$/, "");
const MAX_CATALOG_BYTES = 5 * 1024 * 1024;
const MAX_API_REQUEST_BYTES = 4 * 1024 * 1024;
const NUMBER_FORMATTER = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
const CURRENCY_FORMATTER = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2,
});
const CURRENCY_FIELDS = new Set([
  "vendor_price",
  "calculated_cost",
  "dynamic_selling_price",
  "projected_profit",
]);
const TABLE_COLUMNS = [
  ["status", "Status"],
  ["item_name", "Vendor item"],
  ["matched_master_sku", "Matched SKU"],
  ["vendor_price", "Vendor price"],
  ["calculated_cost", "Company cost"],
  ["dynamic_selling_price", "Selling price"],
  ["projected_profit", "Profit / unit"],
  ["achieved_margin", "Margin %"],
  ["match_score", "Match score"],
  ["category", "Category"],
  ["seo_description", "Description"],
];

function formatCellValue(value, field) {
  if (typeof value === "number" && Number.isFinite(value)) {
    return CURRENCY_FIELDS.has(field)
      ? CURRENCY_FORMATTER.format(value)
      : NUMBER_FORMATTER.format(value);
  }
  return value ?? "";
}

function resizeTextArea(element) {
  if (!element) return;
  element.style.height = "auto";
  element.style.height = `${element.scrollHeight}px`;
}

function priceProduct(product, discount, targetMargin) {
  const vendorPrice = Number(product.vendor_price);
  if (!Number.isFinite(vendorPrice) || vendorPrice <= 0) {
    return {
      ...product,
      vendor_price: null,
      calculated_cost: null,
      dynamic_selling_price: null,
      projected_profit: null,
      achieved_margin: null,
      margin_status: "⚪ Missing vendor price",
    };
  }
  const cost = vendorPrice * (1 - discount / 100);
  const selling = cost / (1 - targetMargin / 100);
  const profit = selling - cost;
  const margin = (profit / selling) * 100;
  return {
    ...product,
    vendor_price: vendorPrice,
    calculated_cost: cost,
    dynamic_selling_price: selling,
    projected_profit: profit,
    achieved_margin: margin,
    margin_status: "🟢 Target Met",
  };
}

function priceProductAtSellingPrice(product, value, targetMargin) {
  const sellingPrice = Number(value);
  const cost = Number(product.calculated_cost);
  if (
    value === "" ||
    !Number.isFinite(sellingPrice) ||
    sellingPrice <= 0 ||
    !Number.isFinite(cost) ||
    cost <= 0
  ) {
    return {
      ...product,
      dynamic_selling_price: value === "" ? "" : null,
      projected_profit: null,
      achieved_margin: null,
      margin_status: Number.isFinite(cost) && cost > 0
        ? "⚪ Missing selling price"
        : "⚪ Missing vendor price",
    };
  }

  const profit = sellingPrice - cost;
  const margin = (profit / sellingPrice) * 100;
  const shortfall = targetMargin - margin;
  const marginStatus = shortfall <= 1e-9
    ? "🟢 Target Met"
    : shortfall <= 5 + 1e-9
      ? "🟡 Tight Margin"
      : "🔴 Alert";

  return {
    ...product,
    dynamic_selling_price: sellingPrice,
    projected_profit: profit,
    achieved_margin: margin,
    margin_status: marginStatus,
  };
}

function csvCell(value) {
  let text = String(value ?? "");
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return `"${text.replaceAll('"', '""')}"`;
}

function downloadFile(filename, content, mimeType) {
  const url = URL.createObjectURL(new Blob([content], { type: mimeType }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function App() {
  const [documentFile, setDocumentFile] = useState(null);
  const [catalogFile, setCatalogFile] = useState(null);
  const [discount, setDiscount] = useState(0);
  const [targetMargin, setTargetMargin] = useState(20);
  const [products, setProducts] = useState([]);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");

  function updateProduct(index, field, value) {
    setProducts((current) =>
      current.map((product, rowIndex) => {
        if (rowIndex !== index) return product;
        const updated = { ...product, [field]: value };
        if (field === "vendor_price") return priceProduct(updated, discount, targetMargin);
        if (field === "dynamic_selling_price") {
          return priceProductAtSellingPrice(updated, value, targetMargin);
        }
        return updated;
      }),
    );
  }

  function updatePricingRule(field, value) {
    const nextDiscount = field === "discount" ? value : discount;
    const nextTargetMargin = field === "targetMargin" ? value : targetMargin;
    if (field === "discount") setDiscount(value);
    else setTargetMargin(value);
    setProducts((current) =>
      current.map((product) => priceProduct(product, nextDiscount, nextTargetMargin)),
    );
  }

  async function submitDocument(event) {
    event.preventDefault();
    if (!documentFile) return;
    if (!API_URL) {
      setStatus("The backend URL is not configured. Set VITE_API_URL in Vercel.");
      return;
    }
    if (documentFile.size > MAX_DOCUMENT_BYTES) {
      setStatus("Choose a document no larger than 25 MB.");
      return;
    }
    if (catalogFile && catalogFile.size > MAX_CATALOG_BYTES) {
      setStatus("The master catalog CSV must be no larger than 5 MB.");
      return;
    }

    setBusy(true);
    setProducts([]);
    try {
      const onProgress = (message) => setStatus(message);
      setStatus("Reading document in your browser…");
      const text = await extractDocumentText(documentFile, onProgress);
      if (!text.trim()) throw new Error("No readable text was found in the document.");

      const masterCatalogCsv = catalogFile ? await catalogFile.text() : "";
      const requestBody = JSON.stringify({
        text,
        master_catalog_csv: masterCatalogCsv,
        vendor_discount_pct: discount,
        target_margin_pct: targetMargin,
      });
      if (new TextEncoder().encode(requestBody).byteLength > MAX_API_REQUEST_BYTES) {
        throw new Error(
          "The document text and master catalog exceed the 4 MB API request limit. Choose a smaller CSV.",
        );
      }
      setStatus("Extracting, matching, and pricing products…");
      const response = await fetch(`${API_URL}/extract-catalog-text`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: requestBody,
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) {
        const progress = result.completed_chunks !== undefined
          ? ` (${result.completed_chunks}/${result.total_chunks} chunks completed; partial output is not shown)`
          : "";
        throw new Error(`${result.error || `Request failed (${response.status})`}${progress}`);
      }
      setProducts(result.products.map((product) => priceProduct(product, discount, targetMargin)));
      setStatus(`Done. ${result.products.length} product(s) extracted.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Document processing failed.");
    } finally {
      setBusy(false);
    }
  }

  function downloadCsv() {
    if (!products.length) return;
    const fields = [...new Set(products.flatMap((product) => Object.keys(product)))];
    const csv = [
      fields.map(csvCell).join(","),
      ...products.map((product) => fields.map((field) => csvCell(product[field])).join(",")),
    ].join("\r\n");
    downloadFile("catalog.csv", csv, "text/csv;charset=utf-8");
  }

  async function downloadExcel() {
    if (!products.length) return;
    try {
      const XLSX = await import("@e965/xlsx");
      const fields = [...new Set(products.flatMap((product) => Object.keys(product)))];
      const worksheet = XLSX.utils.json_to_sheet(products, { header: fields });
      const workbook = XLSX.utils.book_new();
      XLSX.utils.book_append_sheet(workbook, worksheet, "Catalog");
      XLSX.writeFile(workbook, "catalog.xlsx");
      setStatus("Excel workbook downloaded.");
    } catch (error) {
      setStatus(
        `Excel export failed: ${error instanceof Error ? error.message : "Unexpected error."}`,
      );
    }
  }

  const visibleTableColumns = catalogFile
    ? TABLE_COLUMNS
    : TABLE_COLUMNS.filter(([field]) => !["status", "matched_master_sku"].includes(field));

  return (
    <main className="workspace">
      <header className="hero">
        <p className="eyebrow">Vendor catalog operations</p>
        <div className="hero-title-row">
          <h1
            onPointerMove={(event) => {
              const bounds = event.currentTarget.getBoundingClientRect();
              const position = ((event.clientX - bounds.left) / bounds.width) * 100;
              event.currentTarget.style.setProperty(
                "--title-blue-position",
                `${Math.min(100, Math.max(0, position))}%`,
              );
            }}
            onPointerLeave={(event) => {
              event.currentTarget.style.setProperty("--title-blue-position", "100%");
            }}
          >
            Universal Catalog Sync
          </h1>
        </div>
        <p>Extract vendor prices, match your master SKUs, and review pricing in one place.</p>
      </header>

      <form className="panel upload-form" onSubmit={submitDocument}>
        <label className="field">
          <span>Vendor PDF or image</span>
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.webp,.bmp,application/pdf,image/png,image/jpeg,image/webp,image/bmp"
            onChange={(event) => setDocumentFile(event.target.files?.[0] || null)}
            required
          />
          <small>Up to 25 MB; PDFs up to {MAX_PDF_PAGES} pages. OCR runs in your browser.</small>
        </label>

        <label className="field">
          <span>Master catalog CSV <em>(optional)</em></span>
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(event) => setCatalogFile(event.target.files?.[0] || null)}
          />
          <small>Requires a product Name or SKU column. Maximum 5 MB; API request is capped at 4 MB.</small>
        </label>

        <div className="pricing-controls">
          <label className="field">
            <span>Vendor discount: {discount}%</span>
            <input
              type="range"
              min="0"
              max="30"
              step="1"
              value={discount}
              onChange={(event) => updatePricingRule("discount", Number(event.target.value))}
            />
          </label>
          <label className="field">
            <span>Target margin: {targetMargin}%</span>
            <input
              type="range"
              min="5"
              max="50"
              step="1"
              value={targetMargin}
              onChange={(event) => updatePricingRule("targetMargin", Number(event.target.value))}
            />
          </label>
        </div>

        <button className="primary-button" type="submit" disabled={busy || !documentFile}>
          {busy ? "Processing…" : "Extract and match"}
        </button>
        <p className="status" role="status" aria-live="polite">{status}</p>
      </form>

      {products.length > 0 && (
        <section className="panel results">
          <div className="results-heading">
            <div>
              <p className="eyebrow">Review and correct</p>
              <h2>{products.length} extracted products</h2>
            </div>
            <div className="export-actions">
              <button type="button" onClick={() => downloadFile("catalog.json", JSON.stringify({ products }, null, 2), "application/json")}>Download JSON</button>
              <button type="button" onClick={downloadCsv}>Download CSV</button>
              <button type="button" onClick={downloadExcel}>Download Excel (.xlsx)</button>
            </div>
          </div>
          <div className="table-scroll">
            <table>
              <thead>
              <tr>{visibleTableColumns.map(([, title]) => <th key={title}>{title}</th>)}</tr>
              </thead>
              <tbody>
                {products.map((product, index) => (
                  <tr key={`${index}-${product.item_name}`}>
                  {visibleTableColumns.map(([field]) => (
                      <td key={field}>
                        {field === "item_name" ? (
                          <textarea
                            ref={resizeTextArea}
                            className="item-name-input"
                            aria-label={`Vendor item row ${index + 1}`}
                            rows="1"
                            value={formatCellValue(product[field])}
                            onChange={(event) => {
                              resizeTextArea(event.currentTarget);
                              updateProduct(index, field, event.target.value);
                            }}
                          />
                        ) : ["vendor_price", "dynamic_selling_price"].includes(field) ? (
                          <div className="currency-input">
                            <span aria-hidden="true">₹</span>
                            <input
                              aria-label={`${TABLE_COLUMNS.find(([key]) => key === field)?.[1]} row ${index + 1}`}
                              type="number"
                              min="0"
                              step="any"
                              value={typeof product[field] === "number" ? product[field].toFixed(2) : ""}
                              onChange={(event) => updateProduct(index, field, event.target.value)}
                            />
                          </div>
                        ) : ["item_name", "matched_master_sku", "category"].includes(field) ? (
                          <input
                            aria-label={`${TABLE_COLUMNS.find(([key]) => key === field)?.[1]} row ${index + 1}`}
                            type="text"
                            value={formatCellValue(product[field])}
                            onChange={(event) => updateProduct(index, field, event.target.value)}
                          />
                        ) : (
                          formatCellValue(product[field], field)
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="hint">Edits are included in downloads. Changing vendor price recalculates cost and margin locally.</p>
        </section>
      )}
      <footer>Documents are processed in your browser. Extracted text and the optional catalog are sent to the configured backend for AI extraction and matching.</footer>
    </main>
  );
}

export default App;
