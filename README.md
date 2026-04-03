# DDR AI Pipeline & Dashboard

A complete Python pipeline and interactive Streamlit web dashboard to generate an automated **Detailed Diagnostic Report (DDR)** from:
- Inspection report PDFs
- Thermal imaging report PDFs

The system uses advanced parsing to extract text and images, merge findings by area, apply rule-based mapping (pairing specific inspection photos and thermal evidence logically), detect duplicates and conflicts using AI, apply reasoning, and outputs clean, client-ready reports in PDF and CSV format via an intuitive UI.

## Project Structure

```text
project_root/
  app/
    main.py
  pipeline/
    pdf_loader.py
    text_extractor.py
    image_extractor.py
    image_loader.py
    observation_parser.py
    observation_mapper.py
    deduplicator.py
    conflict_detector.py
    reasoning_engine.py
    prompt_templates.py
    ddr_formatter.py
    report_generator.py
  models/
    embeddings.py
  data/
    images/
      inspection/
      thermal/
  reports/
  streamlit_app.py
  requirements.txt
  README.md
```

## Architecture & Features

1. **Intelligent Ingestion**: Streamlit UI and FastAPI endpoints handle `inspection_pdf` and `thermal_pdf` uploads seamlessly.
2. **Robust Content Extraction**:
   - `pdfplumber` for text extraction.
   - `PyMuPDF` securely extracts embedded images and thermal photography cross-referenced continuously by caption numbers.
3. **Evidence Mapping (`observation_mapper.py`)**:
   - Rule-based mappings automatically associate isolated observation blocks with their correct inspection "Photo X" visual evidence.
   - Thermal images map cleanly based on detected anomalies.
4. **Duplicate Removal (`deduplicator.py`)**:
   - Analyzes observations via sentence embeddings (`sentence-transformers`).
   - Discards duplicates based on nearest-neighbor similarity via `FAISS`.
5. **Conflict Target Detection (`conflict_detector.py`)**:
   - Identifies contradictions (e.g., "no leakage" vs thermal moisture indicators).
6. **Reasoning Engine (`reasoning_engine.py`)**:
   - Uses OpenAI API and LangChain templates (`prompt_templates.py`) to derive root causes and resolutions.
   - Fallback rule-based severity and recommendations if AI is unavailable.
7. **Smart Presentation Output (`report_generator.py`)**:
   - The PDF Report tightly mirrors the layout and rule-logic of the Streamlit dashboard, discarding unused templates and missing fields dynamically to deliver a beautifully compact, clean presentation featuring space-optimized 3-image grids per block.

## Required Libraries

- PyMuPDF (`fitz`) & pdfplumber & Pillow
- sentence-transformers & faiss-cpu
- openai & langchain
- Streamlit & FastAPI & Uvicorn
- fpdf2

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Optional (for LLM reasoning):
```bash
set OPENAI_API_KEY=your_key_here
```

## Running the Dashboard (Recommended)

Start the interactive web user interface:

```bash
streamlit run streamlit_app.py
```

**Features included:**
- Rapid dual-PDF uploads with validation.
- Live structured area-wise breakdown of findings, logic, and inline photos.
- 1-click downloads for the beautifully formatted **DDR PDF Report** and **CSV** data matrix.

## Running the API Server

```bash
uvicorn app.main:app --reload
```

Open API docs:
- [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

**API Usage (`POST /generate-ddr`)**
Form-data requires `inspection_pdf` and `thermal_pdf`. The response yields server-side paths to finalized local files, heavily distilled insights, and JSON arrays covering every property block.

## Smart Data Handling

- The frontend logic and PDF exporter explicitly hide missing areas or data gaps. You will never see boilerplate "Not Available" text cluttering up your output reports. Reports dynamically compress presentation to only guarantee evidence that actively exists.
