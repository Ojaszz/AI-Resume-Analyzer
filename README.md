# 🧠 AI Resume Analyzer & Job Matcher

A portfolio-ready, local-first web application that analyzes a PDF resume against a job description and produces an **estimated** compatibility score, skill-gap analysis, role recommendations and a downloadable PDF report.

Built with **Python, Streamlit, scikit-learn, PyMuPDF, Pandas, Plotly, Matplotlib and ReportLab**. No paid APIs are used.

> ⚠️ The score is an **estimate** computed locally with TF-IDF/cosine similarity and keyword/skill overlap. It is **not an official ATS score** and does not guarantee interview outcomes.

---

## 📌 Problem Statement

Students and job seekers rarely know how well a specific resume matches a specific job. They cannot easily see:

- Which keywords and technical skills a recruiter is looking for
- Which required skills are missing from their resume
- Which sections are weak or absent
- Which job roles their current skill set actually supports

This project turns a PDF resume and a job description into a clear, evidence-based report — without sending personal data to a third-party service.

---

## ✨ Features

| Area | What it does |
|------|--------------|
| Premium SaaS UI | Sidebar dashboard, white/light-grey canvas, blue/purple accents, metric cards, interactive Plotly charts |
| Resume upload | Extracts text from PDF resumes with PyMuPDF; graceful errors for invalid, encrypted and scanned PDFs with OCR guidance |
| Information extraction | Name, email, phone, professional summary, education, technical skills, experience, projects, certifications |
| Job description analysis | Required skills, preferred skills, education requirements, experience requirements, important keywords |
| Matching engine | TF-IDF vectorization + cosine similarity + keyword coverage + required-skill coverage, blended into a 0–100 **estimated** score |
| Skill gap analysis | Matched, missing and additional skills, coverage percentage, category-level chart, matched-vs-missing donut |
| Recommendations | Missing keywords, weak sections, project/summary tips, skills worth learning, six role suggestions with explanations |
| Analysis history | Up to 20 recent analyses per browser session with saved reports |
| PDF report | Candidate info, score breakdown, skill match, recommendations, role suggestions and analysis summary |
| Sample data | Three realistic internships: AI/ML Engineer, Python Developer, Data Analyst |
| Demo helper | One-click fictional sample resume for quick demos and screenshots |

---

## 🛠️ Technologies Used

| Tool | Purpose |
|------|---------|
| Python 3.9+ | Core language |
| Streamlit | Web dashboard and session state |
| scikit-learn | TF-IDF vectorization and cosine similarity |
| PyMuPDF (`pymupdf` / `fitz`) | PDF text extraction |
| Pandas | Tabular analysis views |
| Plotly | Interactive gauges, bars, donuts |
| Matplotlib | Static visualization support |
| ReportLab | Downloadable PDF report generation |

---

## 📁 Project Structure

```
AI-Resume-Analyzer/
├── app.py                          # Streamlit dashboard (all 7 sections)
├── requirements.txt
├── README.md
├── .gitignore
├── modules/
│   ├── __init__.py
│   ├── resume_parser.py            # PDF extraction + structured resume info
│   ├── job_analyzer.py             # Required/preferred skills, keywords, requirements
│   ├── matching_engine.py          # TF-IDF, cosine similarity, keyword + skill scores
│   ├── skill_extractor.py          # Canonical skill vocabulary, aliases, categories
│   ├── recommendations.py          # Improvement tips + role recommendations
│   └── report_generator.py         # PDF report (bytes + file output)
├── data/
│   └── sample_job_descriptions/
│       ├── README.md
│       ├── ai_ml_engineer_intern.txt
│       ├── python_developer_intern.txt
│       └── data_analyst_intern.txt
├── assets/
│   └── styles.css                  # Premium SaaS theme injected into Streamlit
└── screenshots/
    └── README.md                   # How to capture the dashboard screenshots
```

---

## 🧮 How the Matching Algorithm Works

1. **Text extraction** — PyMuPDF reads the PDF. Invalid/encrypted/scanned files return a clear message instead of crashing.
2. **Normalization** — Skills are canonicalized (`sklearn` → `scikit-learn`, `k8s` → `Kubernetes`) using token-boundary regexes, so short terms like `AI`, `C` and `R` never match inside unrelated words.
3. **TF-IDF vectorization** — Resume and job description are vectorized over a shared vocabulary with unigrams + bigrams and sublinear term frequency.
4. **Cosine similarity** — Cosine similarity between the two vectors becomes the text-overlap signal (scaled to 0–100).
5. **Keyword coverage** — Important JD keywords (skills and capitalized terms) are checked against the resume using safe boundary matching.
6. **Skill coverage** — Required JD skills are compared with resume skills; preferred skills are scored separately.
7. **Weighted score** — `0.40 × cosine + 0.30 × keyword coverage + 0.30 × required-skill coverage`, clamped to 0–100.

Preferred skills are shown but do not inflate the headline score. All recommendations are phrased so the user only adds items they genuinely possess — the system never fabricates experience.

---

## 🚀 Installation (exact commands)

```bash
# 1. Clone your repository
git clone https://github.com/<your-username>/AI-Resume-Analyzer.git
cd AI-Resume-Analyzer

# 2. Create a virtual environment
python -m venv venv

# 3. Activate it
source venv/bin/activate          # macOS / Linux
# venv\Scripts\activate           # Windows PowerShell

# 4. Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 5. Launch the app
streamlit run app.py
```

Open **http://localhost:8501** in your browser.

---

## 📖 Usage

1. Go to **Upload Resume** and either upload a text-based PDF or click **✨ Try with a sample resume**.
2. Go to **Job Matching**, choose one of the three sample internships or paste your own description.
3. The dashboard automatically computes and caches the analysis.
4. Explore **Resume Analysis**, **Skill Gap Analysis** and **Recommendations** from the sidebar.
5. Download the PDF report from **Job Matching**, **Recommendations** or **Analysis History**.
6. Past analyses in the current session appear under **Analysis History**.

For quick demos, deep links such as `http://localhost:8501/?demo=1&page=match`
preload a fictional sample resume and the AI/ML Engineer Intern description.
Replace `match` with `overview`, `upload`, `analysis`, `gaps`,
`recommendations` or `history` to open a specific section.

### Scanned PDFs

If the app reports that no readable text was found, the PDF is likely an image scan. Run OCR first, for example:

```bash
# Optional: install Tesseract OCR and pytesseract, then convert the scan
# to a searchable PDF before uploading it to this app.
pip install pytesseract
```

Then export a text-based PDF and re-upload. Password-protected PDFs must be unlocked first.

---

## 📸 Screenshots

Screenshots can be captured from the running app and stored in `screenshots/`. See [`screenshots/README.md`](screenshots/README.md) for exact steps.

| Section | Screenshot |
|---------|------------|
| Overview dashboard | `screenshots/01_overview.png` |
| Resume upload & extraction | `screenshots/02_upload_resume.png` |
| Job matching score | `screenshots/03_job_matching.png` |
| Skill gap analysis | `screenshots/04_skill_gap.png` |
| Recommendations | `screenshots/05_recommendations.png` |

<!-- Screenshots are added after running the app locally. -->

---

## 🔮 Future Improvements

- Optional OCR mode for scanned resumes (Tesseract / pytesseract)
- Persistent analysis history with SQLite or PostgreSQL
- Multi-resume comparison and batch job-description matching
- Resume builder with guided, truthful bullet-point rewriting
- Cover-letter generation grounded in the detected gaps
- Docker deployment and one-click cloud deployment

---

## 📄 License

MIT License. Built as a B.Tech Artificial Intelligence and Data Science portfolio project.
