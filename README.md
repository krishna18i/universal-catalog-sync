# 📦 Universal AI Vendor Catalog Sync

A clean, intelligent assistant designed to automate how businesses handle vendor rate lists. Whether a supplier sends a clean digital PDF or a quick, handwritten photo taken on a smartphone, this platform reads the document, standardizes the catalog data, and calculates profit margins automatically.

---

### 🌟 Key Capabilities

• 📄 **Multi-Format Reading**

Processes digital PDFs and camera photos seamlessly. Includes built-in image compression to resize high-resolution photos, dropping scan times from minutes down to seconds.

• 🧠 **Resilient AI Extraction**

Uses fast natural language models to extract item details and prices. Built with text chunking and background retry logic to handle large documents reliably without crashing.

• 🎯 **Smart Product Matching**

Compares messy vendor item names against your company's official Master SKU database. Automatically maps recognized products and safely flags unknown items as new SKUs.

• 📈 **Dynamic Profit Engine**

Acts as a real-time financial helper. Applies company target margin rules to calculate wholesale cost, recommended selling prices, and projected profit, using visual indicators (🟢, 🟡, 🔴) to highlight margin health.

• ✏️ **Interactive Operator Dashboard**

Provides an Excel-like table where team members can double-check AI outputs, adjust pricing, resolve typos, and export Excel, CSV, or JSON files with one click.

---

### 🛠️ Tech Stack & Tools

• **Frontend & Operations UI:** Streamlit (Interactive Web Dashboard & Editable Tables)

• **File Ingestion:** EasyOCR (Multilingual Image Processing) & PDFPlumber (Digital PDF Extraction)

• **AI & Processing Engine:** Groq API (Llama 3.1 8B for JSON Parsing) & RapidFuzz (String Matching)

• **Resilience & Validation:** Pydantic (Data Schema Enforcement) & Tenacity (Automated Retry Logic)

---

### 🔄 Step-by-Step Workflow

1. 📥 **Upload:** Upload a vendor menu or rate list (PDF or Image) and optionally attach your company's Master Catalog CSV.
2. 🔍 **Scan & Extract:** The engine optimizes the file, runs OCR text extraction, and uses AI to pull out item names and quoted rates.
3. ⚙️ **Match & Price:** Extracted items are matched against your master catalog while the system calculates cost prices, selling prices, and profit margins.
4. 📊 **Review & Export:** Review the populated dashboard, make any manual tweaks directly in the table, and download the standardized data as Excel, CSV, or JSON.

---

### 🚀 Getting Started

1. **Install Dependencies:**
```bash
pip install -r requirements.txt
pip install -r requirements-local.txt

```

`requirements-local.txt` adds Streamlit and EasyOCR for the local dashboard.
The Render API uses `requirements.txt`; the React frontend performs image and
scanned-PDF OCR in the browser so the backend avoids loading PyTorch.

2. **Configure API Keys:**
Create a `.env` file in the root folder and add your Groq API key:
```env
GROQ_API_KEY=your_api_key_here

```


3. **Launch the Dashboard:**
```bash
streamlit run streamlit_app.py

```

### HTTP API

Run `python api.py` and send a `POST /extract-catalog` request with a multipart
form field named `file`. Successful requests return the extracted catalog JSON.
If the upstream extraction service fails partway through, the API returns
`502` with `completed_chunks`, `total_chunks`, and `partial_products` for
diagnostics; partial products do not represent a complete catalog. Uploads over
10 MB return a JSON `413` error.

The direct-file `/extract-catalog` route uses EasyOCR for images and scanned
PDF pages. EasyOCR is included only in `requirements-local.txt`, not the Render
runtime dependencies. On Render, use the React frontend, which performs OCR in
the browser and sends extracted text to `/extract-catalog-text`; direct image
or scanned-PDF uploads to `/extract-catalog` are not supported there.

### Deploy the API to Render

Create a Render Web Service from this repository with:

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn api:app --bind 0.0.0.0:$PORT --workers 1 --threads 2`
- Health check path: `/health`
- Environment variables: `GROQ_API_KEY` and `FRONTEND_ORIGINS` (the deployed
  Vercel site origin, for example `https://your-project.vercel.app`)

Render Free services sleep after 15 minutes without traffic and can take about
a minute to wake. They are suitable for testing, not production. Do not store
uploaded files on Render's filesystem; the React client processes them locally.

### Deploy the React frontend to Vercel

Set the Vercel project's Root Directory to `frontend`. Vercel detects Vite;
the build command is `npm run build` and the output directory is `dist`. Set
`VITE_API_URL` to the Render service origin, such as
`https://your-api.onrender.com`.

The browser accepts PDF/image files up to 25 MB and PDFs up to 30 pages. PDF.js
extracts selectable text and Tesseract.js OCRs scanned pages/photos in the
browser. Only extracted text and the optional master catalog CSV are sent to
Render's `/extract-catalog-text` endpoint, so Vercel's function upload limit
does not apply. Text is capped at 50,000 characters and the CSV at 5 MB.

The public extraction endpoint uses your Groq API key and can incur usage. The
beta API limits each IP to 10 extraction requests per hour; its in-memory
counters reset when the service restarts. This is a basic beta safeguard, not
production-grade abuse prevention. Use a persistent rate-limit store through
`RATELIMIT_STORAGE_URI` (install Flask-Limiter's Redis extra when using Redis)
and add a CAPTCHA or user authentication before broadly sharing the public URL.
CORS is not authentication.



---

### 🔮 Future Roadmap

• 🗺️ **Semantic Vector Search:** Upgrading string matching to vector embeddings to support cross-lingual catalog matching (such as Hindi item names to English master SKUs).

• ⚡ **Enterprise API Service:** Wrapping the ingestion engine into FastAPI REST endpoints for direct integration into enterprise ERP systems.