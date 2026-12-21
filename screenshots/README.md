# Screenshots

This folder stores dashboard screenshots for the README and portfolio.

## Capture them locally

1. Start the app:

   ```bash
   source venv/bin/activate
   streamlit run app.py
   ```

2. Open `http://localhost:8501`.
3. Click **✨ Try with a sample resume** on the **Upload Resume** page.
4. Open **Job Matching** and select **AI/ML Engineer Intern**.

   Tip: the app supports demo deep links that preload the fictional sample resume
   and match it to the AI/ML Engineer Intern description:
   `http://localhost:8501/?demo=1&page=overview` (replace `overview` with `upload`,
   `analysis`, `match`, `gaps`, `recommendations` or `history`).

5. Use your browser's screenshot tool (macOS: `Cmd + Shift + 4`, Windows: `Win + Shift + S`) for each section:

| File | Section to capture |
|------|--------------------|
| `01_overview.png` | 🏠 Overview with metric cards and gauge |
| `02_upload_resume.png` | 📄 Upload Resume with extracted information tabs |
| `03_job_matching.png` | 🎯 Job Matching with estimated score and missing keywords |
| `04_skill_gap.png` | 📊 Skill Gap Analysis with charts |
| `05_recommendations.png` | 💡 Recommendations with role alignment chart |

Save the images in this folder using the exact filenames above so the README table renders automatically.

> Screenshots are intentionally not committed as binary files in this starter repository. Capture them after running the app so they match your own browser theme and window size.
