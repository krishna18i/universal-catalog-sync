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

• **Frontend & Operations UI:** React/Vite public app; Streamlit is retained as a local-only legacy dashboard.

• **File Ingestion:** PDF.js and Tesseract.js browser extraction/OCR in the public app; EasyOCR is used only by the optional local Streamlit dashboard.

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

#### Run the public app locally

1. **Install API dependencies:**
```bash
pip install -r requirements.txt
```

2. **Configure the API key:** create a root `.env` file:
```env
GROQ_API_KEY=your_api_key_here
```

3. **Start the API** in one terminal:
```bash
python api.py
```

4. **Start the frontend** in a second terminal:
```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. The development frontend calls the local API at
`http://localhost:5000`. Check API availability at `http://localhost:5000/health`.
Install `requirements-dev.txt` to run the test suite. The optional local
Streamlit dashboard can be run with `requirements-local.txt`.

### Deploy frontend and API on Vercel

Deploy the React frontend and Flask API together as **one Vercel project**:

1. Import this repository into Vercel and set **Root Directory** to the
   repository root (`.`), not `frontend`.
2. Leave Framework Preset, Build Command, and Install Command on automatic
   detection. The root `pyproject.toml` selects Flask entrypoint `api:app`,
   declares the API dependencies, and runs `build_frontend.py`.
3. The build script installs the frontend lockfile and builds React/Vite into
   root `public/`. Vercel serves `/` and frontend assets statically; Flask
   handles API routes such as `/health` and `/extract-catalog-text`.
4. Add `GROQ_API_KEY` to Vercel Environment Variables for Production (and
   Preview if you test preview deployments). Leave `VITE_API_URL` unset so the
   frontend calls the API on the same origin.
5. Deploy. Verify `/` loads the frontend and `/health` returns
   `{"status":"ok"}`. Assign your public domain to this project.

The frontend extracts PDF/image text in the browser and sends only extracted
text and the optional CSV to Flask. It accepts documents up to 25 MB and 30
PDF pages; the API request body is capped at 4 MB to stay below Vercel's 4.5 MB
limit. `GROQ_API_KEY` is required for extraction and may incur provider usage.
The legacy Streamlit dashboard is for local use and is not part of the deployed
React application.

The API's in-memory rate limit is not shared reliably across serverless
instances; add persistent rate limiting and authentication/CAPTCHA before
opening the beta broadly. CORS is not authentication.

### HTTP API

The React app sends `POST /extract-catalog-text` with browser-extracted
document text. `GET /health` is the deployment health check. Upstream
extraction failures return `502` with chunk progress; partial products are
diagnostic only and should not be treated as a complete catalog.

### 🔮 Future Roadmap

• 🗺️ **Semantic Vector Search:** Upgrading string matching to vector embeddings to support cross-lingual catalog matching (such as Hindi item names to English master SKUs).

• ⚡ **Enterprise API Service:** Wrapping the ingestion engine into FastAPI REST endpoints for direct integration into enterprise ERP systems.