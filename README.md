# LinkedIn Certificate Auto-Poster 🎓🚀

An automation tool using **Playwright** and **cross-platform OCR / PDF extraction** to publish certificates (`.png`, `.jpg`, `.jpeg`, `.webp`, `.pdf`) to LinkedIn with tailored captions, smart program bundling, native scheduling, and profile synchronization.

---

## ✨ Key Features

- **Cross-Platform OCR & PDF Extraction:** Reads titles, issuers/organizers, roles, and issue dates directly from certificate images (`winocr` on Windows, `rapidocr-onnxruntime` or `pytesseract` on macOS/Linux) and PDFs (`pypdf`), plus automatic cleanup for common OCR typos (`Al` → `AI`, etc.).
- **Smart Auto-Bundling:** Automatically clusters multiple certificates from the same event or program (e.g., dual team/volunteer certificates) into a single multi-image LinkedIn post with a unified caption.
- **Native LinkedIn Scheduling (`--schedule`):** Spread queued certificates out automatically (e.g., 1 post per day at 9:00 AM) using LinkedIn's built-in scheduler.
- **Add to LinkedIn Profile (`--add-profile`):** Pre-fills LinkedIn's *Licenses & Certifications* form (`Name`, `Issuing organization`, `Issue month/year`, `Credential ID/URL`) using extracted OCR metadata.
- **Optional AI Caption Writer (`--ai`, `--tone`):** Polish captions via the Gemini API (`GEMINI_API_KEY`) in `professional`, `concise`, or `storytelling` tone, with full offline template fallback.
- **SHA-256 Duplicate Prevention:** Tracks both filenames and SHA-256 file hashes in `posted_log.json` and moves uploaded files to `certificates/posted/` — catching duplicates even if renamed.
- **Drag-and-Drop Web Dashboard (`dashboard.py`):** Local browser UI (zero extra dependencies) to upload certificates, inspect detected bundles/OCR metadata, tweak captions, and launch runs.

---

## 🛠️ Setup & Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/adhi-i/linkedin-cert-poster.git
   cd linkedin-cert-poster
   ```

2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```

---

## ⚡ Quick Start

### 1. Add Your Certificates
Drop your certificate files (`.png`, `.jpg`, `.jpeg`, `.webp`, `.pdf`) into `certificates/`, or launch the **Web Dashboard** to drag-and-drop them visually:
```bash
python dashboard.py
```

### 2. Log In Once (First Run)
```bash
python poster.py --login
```
Log in to your LinkedIn account in the browser window that opens, then press **Enter** in the console. Your session is saved locally in `linkedin_profile/`.

### 3. Run the Poster
Double-click **`run.bat`** on Windows or run via CLI:

```bash
# Review Mode (Recommended — stages each post & caption for verification):
python poster.py

# Schedule Mode (Spread posts 1 per day at 09:00):
python poster.py --schedule

# Post + Also add credential to LinkedIn Profile "Licenses & Certifications":
python poster.py --add-profile

# Optional Gemini AI caption polish with tone selection:
set GEMINI_API_KEY=your_api_key_here
python poster.py --ai --tone storytelling

# Force bundle all loose certificates into 1 post:
python poster.py --bundle

# Auto Mode with safe delay between posts:
python poster.py --auto --delay 60
```

---

## ⚙️ Customization

- **`config.json`**: Configure default hashtags, caption templates, AI model/tone, schedule hour/interval, and review mode.
- **`captions.json`** *(optional)*: Copy [`captions.example.json`](captions.example.json) to `captions.json` to override exact titles or captions for specific filenames or bundle names.

---

## 🛡️ Anti-Spam & Privacy Notes

- **Use Scheduling or Safe Delays:** Prefer `--schedule` or reasonable delays (`45s+`) to avoid flooding your followers' feed.
- **Protect Your Session & Keys:** Never share or commit `linkedin_profile/`, `certificates/`, `posted_log.json`, `poster.log`, or API keys. These paths are excluded via `.gitignore`.
