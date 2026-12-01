import os
import sys
import json
import time
import base64
import argparse
import webbrowser
import subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import poster

BASE_DIR = poster.BASE_DIR
ACTIVE_PROCESS = None

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>LinkedIn Certificate Auto-Poster Dashboard</title>
  <style>
    :root {
      color-scheme: light dark;
      --bg: #f6f8fa;
      --surface: #ffffff;
      --surface-2: #f0f3f7;
      --text: #111827;
      --muted: #4b5563;
      --border: #d1d5db;
      --accent: #0a66c2;
      --accent-hover: #004182;
      --ok: #15803d;
      --warn: #b45309;
      --err: #b91c1c;
      --radius: 12px;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --bg: #0d1117;
        --surface: #161b22;
        --surface-2: #21262d;
        --text: #e6edf3;
        --muted: #9da7b3;
        --border: #30363d;
        --accent: #388bfd;
        --accent-hover: #58a6ff;
        --ok: #3fb950;
        --warn: #d29922;
        --err: #f85149;
      }
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    .container {
      max-width: 1100px;
      margin: 0 auto;
      padding: 24px 16px 64px;
    }
    header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 24px;
    }
    h1 { margin: 0; font-size: 1.5rem; }
    .subtitle { margin: 4px 0 0; color: var(--muted); font-size: 0.92rem; }
    .badge {
      display: inline-block;
      padding: 4px 10px;
      border-radius: 999px;
      background: var(--surface-2);
      border: 1px solid var(--border);
      font-size: 0.8rem;
      color: var(--muted);
    }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
      margin-bottom: 20px;
    }
    .dropzone {
      border: 2px dashed var(--accent);
      border-radius: var(--radius);
      padding: 28px 16px;
      text-align: center;
      cursor: pointer;
      transition: background 0.15s ease;
      background: var(--surface-2);
    }
    .dropzone.dragover { background: color-mix(in srgb, var(--accent) 14%, transparent); }
    .dropzone input { display: none; }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      margin-top: 16px;
    }
    label.inline {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 0.9rem;
      cursor: pointer;
    }
    select, input[type="text"], textarea {
      font: inherit;
      color: var(--text);
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 10px;
    }
    textarea { width: 100%; min-height: 140px; resize: vertical; }
    button {
      font: inherit;
      font-weight: 600;
      border: 1px solid transparent;
      border-radius: 8px;
      padding: 9px 14px;
      cursor: pointer;
      background: var(--accent);
      color: #fff;
    }
    button:hover { background: var(--accent-hover); }
    button.secondary {
      background: var(--surface-2);
      color: var(--text);
      border-color: var(--border);
    }
    button.secondary:hover { filter: brightness(0.95); }
    button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }
    .queue-item {
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      margin-top: 14px;
      background: var(--bg);
    }
    .queue-header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      margin-bottom: 10px;
    }
    .meta-grid {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 10px;
    }
    .status-banner {
      padding: 10px 14px;
      border-radius: 8px;
      margin-top: 12px;
      font-size: 0.9rem;
      background: var(--surface-2);
      border: 1px solid var(--border);
      display: none;
    }
    .status-banner.show { display: block; }
    pre.logs {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      max-height: 220px;
      overflow: auto;
      font-size: 0.82rem;
      white-space: pre-wrap;
      margin: 10px 0 0;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.88rem;
    }
    th, td {
      text-align: left;
      padding: 8px 10px;
      border-bottom: 1px solid var(--border);
    }
    th { color: var(--muted); font-weight: 600; }
  </style>
</head>
<body>
  <main class="container">
    <header>
      <div>
        <h1>LinkedIn Certificate Auto-Poster</h1>
        <p class="subtitle">Drop certificates, review OCR bundling &amp; captions, and post or schedule cleanly.</p>
      </div>
      <span id="ocrBadge" class="badge">Loading status...</span>
    </header>

    <section class="card" aria-labelledby="upload-heading">
      <h2 id="upload-heading" style="margin-top:0;font-size:1.1rem;">1. Add Certificates</h2>
      <div id="dropzone" class="dropzone" tabindex="0" role="button" aria-label="Drop certificate files here or press Enter to browse">
        <input id="fileInput" type="file" multiple accept=".png,.jpg,.jpeg,.webp,.pdf">
        <strong>Drag &amp; drop certificates here</strong> or click to browse (<code>.png, .jpg, .pdf</code>)
      </div>
      <div id="uploadStatus" class="status-banner" role="status" aria-live="polite"></div>
    </section>

    <section class="card" aria-labelledby="queue-heading">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
        <h2 id="queue-heading" style="margin:0;font-size:1.1rem;">2. Detected Queue (<span id="queueCount">0</span>)</h2>
        <button id="refreshBtn" class="secondary" type="button">Refresh OCR</button>
      </div>

      <div class="controls">
        <label class="inline" for="toneSelect">Tone:
          <select id="toneSelect">
            <option value="professional">Professional</option>
            <option value="concise">Concise</option>
            <option value="storytelling">Storytelling</option>
          </select>
        </label>
        <label class="inline"><input id="chkAi" type="checkbox"> AI Polish (Gemini)</label>
        <label class="inline"><input id="chkSchedule" type="checkbox"> Schedule 1/day</label>
        <label class="inline"><input id="chkProfile" type="checkbox"> Add to Profile Certifications</label>
        <label class="inline"><input id="chkBundle" type="checkbox"> Force Bundle All</label>
        <label class="inline"><input id="chkAuto" type="checkbox"> Auto-Submit (no prompt)</label>
      </div>

      <div class="controls">
        <button id="runBtn" type="button">Launch LinkedIn Poster</button>
      </div>
      <div id="runStatus" class="status-banner" role="status" aria-live="polite"></div>

      <div id="queueList"></div>
    </section>

    <section class="card" aria-labelledby="logs-heading">
      <h2 id="logs-heading" style="margin-top:0;font-size:1.1rem;">3. Live Logs &amp; History</h2>
      <pre id="logBox" class="logs">Waiting for activity...</pre>
      <h3 style="font-size:0.98rem;margin:18px 0 8px;">Posted / Scheduled Archive (<span id="archiveCount">0</span>)</h3>
      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr><th>File</th><th>Title</th><th>Timestamp</th><th>Extra</th></tr>
          </thead>
          <tbody id="archiveBody"></tbody>
        </table>
      </div>
    </section>
  </main>

  <script>
    const dropzone = document.getElementById("dropzone");
    const fileInput = document.getElementById("fileInput");
    const uploadStatus = document.getElementById("uploadStatus");
    const runStatus = document.getElementById("runStatus");
    const queueList = document.getElementById("queueList");

    function showBanner(el, msg) {
      el.textContent = msg;
      el.classList.add("show");
    }

    dropzone.addEventListener("click", () => fileInput.click());
    dropzone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        fileInput.click();
      }
    });
    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      handleFiles(e.dataTransfer.files);
    });
    fileInput.addEventListener("change", () => handleFiles(fileInput.files));

    async function handleFiles(files) {
      if (!files || !files.length) return;
      const results = [];
      for (const file of files) {
        const b64 = await new Promise((resolve) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result.split(",")[1] || "");
          reader.readAsDataURL(file);
        });
        const resp = await fetch("/api/upload", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ filename: file.name, content_base64: b64 })
        });
        const data = await resp.json();
        results.push(data.message || file.name);
      }
      showBanner(uploadStatus, results.join(" | "));
      fileInput.value = "";
      await loadState();
    }

    async function loadState() {
      const params = new URLSearchParams({
        bundle: document.getElementById("chkBundle").checked ? "1" : "0",
        tone: document.getElementById("toneSelect").value,
        ai: document.getElementById("chkAi").checked ? "1" : "0"
      });
      const resp = await fetch("/api/state?" + params.toString());
      const state = await resp.json();

      document.getElementById("ocrBadge").textContent = "OCR: " + (state.ocr_backend || "Unavailable");
      document.getElementById("queueCount").textContent = String(state.queue.length);
      document.getElementById("archiveCount").textContent = String(state.archive.length);

      queueList.replaceChildren();
      if (!state.queue.length) {
        const empty = document.createElement("p");
        empty.style.color = "var(--muted)";
        empty.textContent = "No unposted certificates in certificates/. Drop files above to stage your next post.";
        queueList.appendChild(empty);
      } else {
        for (const item of state.queue) {
          const card = document.createElement("article");
          card.className = "queue-item";

          const hdr = document.createElement("div");
          hdr.className = "queue-header";
          const strong = document.createElement("strong");
          strong.textContent = item.name;
          const fBadge = document.createElement("span");
          fBadge.className = "badge";
          fBadge.textContent = item.files.join(", ");
          hdr.append(strong, fBadge);
          card.appendChild(hdr);

          const meta = document.createElement("div");
          meta.className = "meta-grid";
          for (const tag of [
            "Title: " + item.title,
            item.organizer ? "Org: " + item.organizer : null,
            item.roles && item.roles.length ? "Roles: " + item.roles.join(", ") : null,
            item.issue_date ? "Date: " + item.issue_date : null
          ].filter(Boolean)) {
            const b = document.createElement("span");
            b.className = "badge";
            b.textContent = tag;
            meta.appendChild(b);
          }
          card.appendChild(meta);

          const titleInput = document.createElement("input");
          titleInput.type = "text";
          titleInput.value = item.title;
          titleInput.style.width = "100%";
          titleInput.style.marginBottom = "8px";
          titleInput.setAttribute("aria-label", "Title for " + item.name);

          const captionBox = document.createElement("textarea");
          captionBox.value = item.caption;
          captionBox.setAttribute("aria-label", "Caption for " + item.name);

          const btnRow = document.createElement("div");
          btnRow.className = "controls";
          const saveBtn = document.createElement("button");
          saveBtn.type = "button";
          saveBtn.className = "secondary";
          saveBtn.textContent = "Save Caption Override";
          saveBtn.addEventListener("click", async () => {
            await fetch("/api/caption", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ key: item.name, title: titleInput.value, caption: captionBox.value })
            });
            showBanner(runStatus, "Saved custom caption for " + item.name);
          });
          btnRow.appendChild(saveBtn);

          card.append(titleInput, captionBox, btnRow);
          queueList.appendChild(card);
        }
      }

      const tbody = document.getElementById("archiveBody");
      tbody.replaceChildren();
      for (const row of state.archive) {
        const tr = document.createElement("tr");
        for (const val of [row.filename, row.title, row.timestamp, row.extra]) {
          const td = document.createElement("td");
          td.textContent = val;
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
      }

      document.getElementById("logBox").textContent = state.logs || "No logs yet.";
    }

    document.getElementById("refreshBtn").addEventListener("click", loadState);
    document.getElementById("toneSelect").addEventListener("change", loadState);
    document.getElementById("chkAi").addEventListener("change", loadState);
    document.getElementById("chkBundle").addEventListener("change", loadState);

    document.getElementById("runBtn").addEventListener("click", async () => {
      const resp = await fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          schedule: document.getElementById("chkSchedule").checked,
          add_profile: document.getElementById("chkProfile").checked,
          bundle: document.getElementById("chkBundle").checked,
          auto: document.getElementById("chkAuto").checked,
          ai: document.getElementById("chkAi").checked,
          tone: document.getElementById("toneSelect").value
        })
      });
      const data = await resp.json();
      showBanner(runStatus, data.message);
    });

    loadState();
    setInterval(async () => {
      try {
        const r = await fetch("/api/logs");
        const d = await r.json();
        document.getElementById("logBox").textContent = d.logs || "";
      } catch (e) {}
    }, 3000);
  </script>
</body>
</html>
"""


def get_active_ocr_label() -> str:
    names = []
    if poster.WINOCR_AVAILABLE:
        names.append("Windows OCR")
    if poster.RAPIDOCR_AVAILABLE:
        names.append("RapidOCR")
    if poster.TESSERACT_AVAILABLE:
        names.append("Tesseract")
    if poster.PYPDF_AVAILABLE:
        names.append("pypdf")
    return ", ".join(names) if names else "Filename fallback"


def read_log_tail(max_lines: int = 35) -> str:
    if not poster.LOG_FILE_PATH.exists():
        return ""
    try:
        lines = poster.LOG_FILE_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-max_lines:])
    except Exception:
        return ""


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/logs":
            self._send_json(200, {"logs": read_log_tail()})
            return

        if path == "/api/state":
            from urllib.parse import parse_qs, urlparse
            qs = parse_qs(urlparse(self.path).query)
            bundle = qs.get("bundle", ["0"])[0] == "1"
            tone = qs.get("tone", ["professional"])[0]
            ai = qs.get("ai", ["0"])[0] == "1"

            cfg = poster.load_config()
            cert_dir = Path(cfg.get("certificates_dir", "./certificates"))
            if not cert_dir.is_absolute():
                cert_dir = BASE_DIR / cert_dir
            cert_dir.mkdir(parents=True, exist_ok=True)

            posted_log = poster.load_posted_log()
            custom_captions = poster.load_custom_captions()
            queue = poster.build_queue(cert_dir, posted_log, bundle_all=bundle)

            queue_data = []
            for itm in queue:
                title, caption = poster.generate_post_content_for_item(
                    itm, cfg, custom_captions, use_ai=ai, tone=tone
                )
                feats = getattr(itm, "features", []) or [poster.extract_certificate_features(f) for f in itm.files]
                roles = []
                for ft in feats:
                    for r in ft.get("roles", []):
                        if r not in roles:
                            roles.append(r)
                org = next((ft.get("institution") for ft in feats if ft.get("institution")), "")
                mo = next((ft.get("issue_month") for ft in feats if ft.get("issue_month")), None)
                yr = next((ft.get("issue_year") for ft in feats if ft.get("issue_year")), None)
                issue_date = f"{mo}/{yr}" if (mo and yr) else (str(yr) if yr else "")

                queue_data.append({
                    "name": itm.name,
                    "files": [f.name for f in itm.files],
                    "title": title,
                    "organizer": org,
                    "roles": roles,
                    "issue_date": issue_date,
                    "caption": caption,
                })

            archive_rows = []
            for fname, entry in posted_log.items():
                if not isinstance(entry, dict):
                    continue
                extra_parts = []
                if entry.get("scheduled_for"):
                    extra_parts.append(f"Scheduled: {entry['scheduled_for']}")
                if entry.get("added_to_profile"):
                    extra_parts.append("Added to Profile")
                archive_rows.append({
                    "filename": fname,
                    "title": entry.get("title", ""),
                    "timestamp": entry.get("timestamp", ""),
                    "extra": ", ".join(extra_parts) or "Posted",
                })
            archive_rows.reverse()

            self._send_json(200, {
                "ocr_backend": get_active_ocr_label(),
                "queue": queue_data,
                "archive": archive_rows,
                "logs": read_log_tail(),
            })
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        global ACTIVE_PROCESS
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            self._send_json(400, {"message": "Invalid JSON body"})
            return

        if self.path == "/api/upload":
            safe_name = Path(body.get("filename", "")).name
            if not safe_name or Path(safe_name).suffix.lower() not in poster.SUPPORTED_EXTENSIONS:
                self._send_json(400, {"message": f"Unsupported file: {safe_name}"})
                return

            cfg = poster.load_config()
            cert_dir = Path(cfg.get("certificates_dir", "./certificates"))
            if not cert_dir.is_absolute():
                cert_dir = BASE_DIR / cert_dir
            cert_dir.mkdir(parents=True, exist_ok=True)

            raw_bytes = base64.b64decode(body.get("content_base64", ""))
            dest = cert_dir / safe_name
            dest.write_bytes(raw_bytes)

            posted_log = poster.load_posted_log()
            poster.backfill_posted_hashes(cert_dir, posted_log)
            if poster.is_file_posted(dest, posted_log):
                self._send_json(200, {"message": f"Duplicate detected: {safe_name} matches an already-posted certificate."})
                return

            self._send_json(200, {"message": f"Uploaded {safe_name} to certificates/."})
            return

        if self.path == "/api/caption":
            key = body.get("key", "").strip()
            if not key:
                self._send_json(400, {"message": "Missing caption key"})
                return
            custom = poster.load_custom_captions()
            custom[key] = {
                "title": body.get("title", key),
                "caption": body.get("caption", ""),
            }
            poster.save_custom_captions(custom)
            self._send_json(200, {"message": f"Saved custom caption for {key}."})
            return

        if self.path == "/api/run":
            if ACTIVE_PROCESS and ACTIVE_PROCESS.poll() is None:
                self._send_json(409, {"message": "Poster process is already running."})
                return

            cmd = [sys.executable, str(BASE_DIR / "poster.py")]
            if body.get("schedule"):
                cmd.append("--schedule")
            if body.get("add_profile"):
                cmd.append("--add-profile")
            if body.get("bundle"):
                cmd.append("--bundle")
            if body.get("auto"):
                cmd.append("--auto")
            if body.get("ai"):
                cmd.append("--ai")
            tone = body.get("tone")
            if tone in {"professional", "concise", "storytelling"}:
                cmd.extend(["--tone", tone])

            ACTIVE_PROCESS = subprocess.Popen(cmd, cwd=str(BASE_DIR))
            self._send_json(200, {"message": f"Started LinkedIn Poster ({' '.join(cmd[2:]) or 'Review Mode'}). Check browser window!"})
            return

        self._send_json(404, {"error": "Not found"})


def main():
    parser = argparse.ArgumentParser(description="LinkedIn Certificate Poster Web Dashboard")
    parser.add_argument("--port", type=int, default=8765, help="Local port (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the web browser")
    args = parser.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler)
    url = f"http://127.0.0.1:{args.port}"
    print(f"🌐 Dashboard running at {url} (Press Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
