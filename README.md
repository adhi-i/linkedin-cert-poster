# LinkedIn Certificate Auto-Poster 🎓🚀

An automation tool using **Playwright** and **Windows OCR / PDF extraction** to publish certificates (`.png`, `.jpg`, `.jpeg`, `.webp`, `.pdf`) to LinkedIn with tailored captions, smart program bundling, and duplicate-post prevention.

---

## ✨ Key Features

- **OCR & PDF Text Extraction:** Reads event titles, issuers/organizers, certificate types, and roles directly from certificate images (via `winocr`) and PDFs (via `pypdf`) — no reliance on clean filenames.
- **Smart Auto-Bundling:** Automatically detects multiple certificates belonging to the same event or program (e.g., dual volunteer/team certificates for the same fest) and stages them together in a single multi-image LinkedIn post with a combined caption.
- **Folder & Manual Bundling:** Group unrelated certificates into a subfolder inside `certificates/` or pass `--bundle` to post multiple files together.
- **Duplicate Prevention:** Tracks published files in `posted_log.json` and moves uploaded certificates to `certificates/posted/`.
- **Review & Hands-Free Auto Modes:** Stage posts for visual inspection in the browser before publishing, or run automatically with configurable delays.
- **Persistent Login:** Saves browser state locally in `linkedin_profile/` so you only log in once.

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

   > **Note:** `winocr` uses Windows native OCR and works on Windows 10/11. PDF extraction (`pypdf`) works cross-platform.

---

## ⚡ Quick Start

### 1. Add Your Certificates
Drop your certificate files (`.png`, `.jpg`, `.jpeg`, `.webp`, `.pdf`) into the `certificates/` folder.
- Related certificates from the same program are **automatically bundled** into one post.
- To force custom grouping, put files inside a subfolder under `certificates/`.

### 2. Log In Once (First Run)
```bash
python poster.py --login
```
Log in to your LinkedIn account in the browser window that opens, then press **Enter** in the console. Your session is saved locally in `linkedin_profile/`.

### 3. Run the Poster
Double-click **`run.bat`** on Windows or run via terminal:

```bash
# Review Mode (Recommended — stages each post & caption for you to verify):
python poster.py

# Bundle Mode (force all loose certificates into a single post):
python poster.py --bundle

# Auto Mode (hands-free posting with safe delay between posts):
python poster.py --auto --delay 60
```

---

## ⚙️ Customization

- **`config.json`**: Configure default hashtags, caption templates, review mode, and delay between posts.
- **`captions.json`** *(optional)*: Copy [`captions.example.json`](captions.example.json) to `captions.json` to define exact custom titles or captions for specific filenames or bundle names.

---

## 🛡️ Anti-Spam & Privacy Notes

- **Use Safe Delays:** Keep reasonable delays (`45s+`) and avoid bulk-posting too many posts at once.
- **Protect Your Session:** Never share or commit `linkedin_profile/`, `certificates/`, `posted_log.json`, or `poster.log`. These are already excluded via `.gitignore`.
