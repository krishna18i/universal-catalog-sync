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

To avoid depending on the Vercel Services beta, deploy the app as **two
standard Vercel projects** from this same Git repository. Both the React
frontend and Flask API run on Vercel.

#### 1. Deploy the Flask API

- Create a Vercel project connected to this repository.
- Set **Root Directory** to the repository root (`.`).
- Leave Framework Preset, Build Command, and Install Command on automatic
  detection. Do not set the root to `frontend`.
- The root `pyproject.toml` declares Python `>=3.12,<3.14`, all API runtime
  dependencies, and the Flask entrypoint `api:app`. `requirements.txt`
  contains the same runtime dependencies for local setup.
- Add `GROQ_API_KEY` and `FRONTEND_ORIGINS` to the project's Environment
  Variables. `FRONTEND_ORIGINS` must be the exact frontend origin, without a
  trailing slash. Redeploy after setting these values.
- Verify `https://<api-project>.vercel.app/health` returns
  `{"status":"ok"}`.

#### 2. Deploy the React frontend

- Create another Vercel project from the same repository.
- Set **Root Directory** to `frontend`.
- Let Vercel detect Vite; build command is `npm run build` and output folder
  is `dist`.
- Set `VITE_API_URL` to the API project's origin, without a trailing slash,
  for example `https://<api-project>.vercel.app`.
- Deploy and open this project's URL. Assign your public custom domain to this
  frontend project; the API keeps its own Vercel URL or API subdomain.

Both Vercel projects redeploy from Git pushes. The frontend extracts PDF/image
text in the browser and sends only extracted text and the optional CSV to the
API. It accepts documents up to 25 MB and 30 PDF pages; the API request body is
capped at 4 MB to stay below Vercel's 4.5 MB limit. `GROQ_API_KEY` is required
for extraction and may incur provider usage. The legacy Streamlit dashboard is
for local use and is not part of the deployed React application.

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