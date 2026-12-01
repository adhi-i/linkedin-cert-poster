import os
import re
import sys
import json
import time
import shutil
import random
import hashlib
import logging
import argparse
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

# Fix Windows console Unicode/cp1252 encoding
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

if sys.platform == "win32":
    import msvcrt
else:
    msvcrt = None

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

try:
    import pypdf
    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

WINOCR_AVAILABLE = False
RAPIDOCR_AVAILABLE = False
TESSERACT_AVAILABLE = False
_RAPIDOCR_ENGINE = None

if sys.platform == "win32":
    try:
        import winocr
        WINOCR_AVAILABLE = True
    except ImportError:
        pass

try:
    from rapidocr_onnxruntime import RapidOCR
    RAPIDOCR_AVAILABLE = True
except ImportError:
    pass

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    pass

OCR_AVAILABLE = PIL_AVAILABLE and (WINOCR_AVAILABLE or RAPIDOCR_AVAILABLE or TESSERACT_AVAILABLE)

OCR_EXECUTOR = ThreadPoolExecutor(max_workers=2)
TEXT_CACHE = {}

BASE_DIR = Path(__file__).parent.resolve()
DEFAULT_CONFIG_PATH = BASE_DIR / "config.json"
POSTED_LOG_PATH = BASE_DIR / "posted_log.json"
CAPTIONS_PATH = BASE_DIR / "captions.json"
USER_DATA_DIR = BASE_DIR / "linkedin_profile"
LOG_FILE_PATH = BASE_DIR / "poster.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(str(LOG_FILE_PATH), mode="a", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
log = logging.getLogger("Poster")

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".pdf"}
PRESERVE_UPPER = {
    "IEEE", "PES", "RAS", "AWS", "GCP", "API", "AI", "ML", "SQL",
    "UI", "UX", "HTML", "CSS", "JS", "IT", "IOT", "CYA", "SJCET",
    "NPTEL", "CSI", "ACM", "IETE", "NLP", "LLM", "DevOps"
}

KNOWN_ISSUERS = [
    "Google", "Amazon Web Services", "AWS", "Microsoft", "Coursera",
    "Udemy", "edX", "IBM", "Meta", "DeepLearning.AI", "Cisco",
    "Oracle", "Harvard", "Stanford", "MIT", "LinkedIn Learning",
    "Salesforce", "Kubernetes", "Docker", "FreeCodeCamp", "NPTEL"
]

TOPIC_HASHTAGS = {
    "python": ["#Python", "#Programming"],
    "java": ["#Java", "#SoftwareEngineering"],
    "c++": ["#CPlusPlus", "#Programming"],
    "aws": ["#AWS", "#CloudComputing"],
    "cloud": ["#CloudComputing", "#DevOps"],
    "azure": ["#Azure", "#Cloud"],
    "gcp": ["#GoogleCloud", "#GCP"],
    "machine learning": ["#MachineLearning", "#AI"],
    "ai": ["#ArtificialIntelligence", "#TechTrends"],
    "data science": ["#DataScience", "#DataAnalytics"],
    "data": ["#DataAnalysis", "#BigData"],
    "deep learning": ["#DeepLearning", "#NeuralNetworks"],
    "cyber": ["#CyberSecurity", "#InfoSec"],
    "security": ["#CyberSecurity", "#InfoSec"],
    "penetration testing": ["#PenetrationTesting", "#CyberSecurity", "#EthicalHacking"],
    "pentesting": ["#PenetrationTesting", "#CyberSecurity", "#EthicalHacking"],
    "ethical hacking": ["#EthicalHacking", "#CyberSecurity"],
    "react": ["#ReactJS", "#WebDev"],
    "web": ["#WebDevelopment", "#Frontend"],
    "full stack": ["#FullStack", "#SoftwareDevelopment"],
    "docker": ["#Docker", "#DevOps", "#Containers"],
    "kubernetes": ["#Kubernetes", "#DevOps"],
    "sql": ["#SQL", "#Databases"],
    "devops": ["#DevOps", "#CI_CD"],
    "ieee": ["#IEEE", "#Engineering"],
    "pes": ["#IEEEPES", "#PowerAndEnergy"],
    "ras": ["#IEEERAS", "#Robotics"],
    "robot": ["#Robotics", "#RobotLearning"],
    "energy": ["#PowerSystems", "#RenewableEnergy", "#SmartEnergy"],
    "smart energy": ["#SmartEnergy", "#CleanTech", "#Sustainability"],
    "iot": ["#IoT", "#InternetOfThings"],
    "mobile": ["#MobileDev", "#AppDevelopment"],
    "flutter": ["#Flutter", "#MobileDevelopment"],
    "blockchain": ["#Blockchain", "#Web3"],
    "asthra": ["#Asthra", "#Asthra11", "#SJCET", "#TechnicalFest"],
    "fest": ["#TechnicalFest", "#Innovation", "#Leadership", "#EventManagement"],
    "hackathon": ["#Hackathon", "#Coding", "#Innovation", "#ProblemSolving"]
}


class BatchItem:
    def __init__(self, name: str, files: list[Path], is_folder: bool = False, folder_path: Path = None):
        self.name = name
        self.files = files
        self.is_folder = is_folder
        self.folder_path = folder_path


def copy_to_clipboard(text: str):
    try:
        import subprocess
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", "$input | Set-Clipboard"],
            input=text.encode("utf-8"),
            check=False,
            timeout=3
        )
    except Exception:
        pass


def load_config():
    default_config = {
        "certificates_dir": "./certificates",
        "review_mode": True,
        "delay_between_posts_seconds": 45,
        "schedule_hour": 9,
        "schedule_interval_days": 1,
        "add_to_profile": False,
        "ai_enabled": False,
        "ai_tone": "professional",
        "gemini_api_key": "",
        "gemini_model": "gemini-2.5-flash",
        "default_tags": [
            "#ContinuousLearning",
            "#Certification",
            "#Achievement",
            "#ProfessionalGrowth",
            "#CareerDevelopment"
        ],
        "caption_templates": [
            "🎓 Excited to share that I have earned the certification for **{title}**{issuer_phrase}!\n\nKey Highlights & Takeaways:\n✅ Mastered core principles and practical workflows\n✅ Strengthened hands-on problem-solving skills\n✅ Prepared to apply these methodologies to real-world projects\n\nContinuous learning is key to staying ahead in tech. Looking forward to putting this knowledge to work! 🚀\n\n{tags}",
            "🚀 Milestone Achieved: Completed **{title}**{issuer_phrase}!\n\nThe journey of upskilling never stops. Investing time in deepening expertise and learning emerging industry practices is always rewarding.\n\nThank you to everyone who supported this learning path! 💡\n\n{tags}",
            "🌟 Proud to add another credential to my learning journey: **{title}**{issuer_phrase}!\n\nExpanding knowledge step by step and staying curious. Onto the next milestone! 🎯\n\nWhat are your favorite resources or practices related to {title}? Would love to hear your insights below! 👇\n\n{tags}"
        ]
    }
    if DEFAULT_CONFIG_PATH.exists():
        try:
            with open(DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
                user_cfg = json.load(f)
                default_config.update(user_cfg)
        except Exception as e:
            log.warning(f"Could not read config.json ({e}), using default settings.")
    return default_config


def compute_file_hash(file_path: Path) -> str:
    """Computes SHA-256 hash of a file to detect duplicates regardless of filename."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def get_known_hashes(posted_log: dict) -> set[str]:
    hashes = set()
    for entry in posted_log.values():
        if isinstance(entry, dict) and entry.get("sha256"):
            hashes.add(entry["sha256"])
    return hashes


def backfill_posted_hashes(cert_dir: Path, posted_log: dict) -> bool:
    """Ensures previously archived files in certificates/posted/ also have SHA-256 hashes recorded."""
    posted_folder = cert_dir / "posted"
    if not posted_folder.exists():
        return False
    updated = False
    for filename, entry in posted_log.items():
        if isinstance(entry, dict) and not entry.get("sha256"):
            archived = posted_folder / filename
            if archived.exists() and archived.is_file():
                try:
                    entry["sha256"] = compute_file_hash(archived)
                    updated = True
                except Exception:
                    pass
    if updated:
        save_posted_log(posted_log)
    return updated


def is_file_posted(file_path: Path, posted_log: dict, known_hashes: set[str] = None) -> bool:
    """Checks both filename and SHA-256 content hash against posted_log."""
    if file_path.name in posted_log:
        return True
    if known_hashes is None:
        known_hashes = get_known_hashes(posted_log)
    if known_hashes:
        try:
            file_hash = compute_file_hash(file_path)
            if file_hash in known_hashes:
                log.info(f"🛡️ Duplicate content detected (renamed copy of already-posted certificate): {file_path.name}")
                return True
        except Exception:
            pass
    return False


def load_posted_log():
    if POSTED_LOG_PATH.exists():
        try:
            with open(POSTED_LOG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_posted_log(log_data):
    try:
        with open(POSTED_LOG_PATH, "w", encoding="utf-8") as f:
            json.dump(log_data, f, indent=2)
    except Exception as e:
        log.warning(f"Could not save posted log: {e}")


def load_custom_captions():
    if CAPTIONS_PATH.exists():
        try:
            with open(CAPTIONS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_custom_captions(captions_data: dict):
    try:
        with open(CAPTIONS_PATH, "w", encoding="utf-8") as f:
            json.dump(captions_data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        log.warning(f"Could not save captions.json: {e}")


def clean_title_from_filename(filename: str) -> str:
    name_without_ext = Path(filename).stem
    name_without_ext = re.sub(r"(?i)\b(jpeg|jpg|png|pdf)\b", "", name_without_ext)
    cleaned = re.sub(r"[_\-\.]+", " ", name_without_ext)
    words = []
    for w in cleaned.split():
        w_upper = w.upper()
        if w_upper in PRESERVE_UPPER:
            words.append(w_upper)
        else:
            words.append(w.capitalize())
    return " ".join(words) if words else "New Certification"


def clean_ocr_text(raw_text: str) -> str:
    """Normalizes whitespace and repairs common OCR misreads."""
    if not raw_text:
        return ""
    cleaned = re.sub(r"\s+", " ", raw_text).strip()
    # Fix OCR mistaking uppercase 'AI' for 'Al' in technical contexts
    cleaned = re.sub(
        r"\bAl(?=\s+(?:for|in|and|with|powered|driven|based|systems|tools|models|learning|energy|tech|solutions|essentials|fundamentals)\b)",
        "AI",
        cleaned,
    )
    cleaned = re.sub(r"(?:\+|'|1)1?EEE\b", "IEEE", cleaned)
    cleaned = re.sub(r"\bCERTICATE\b", "CERTIFICATE", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bST\.?\s*[)!]OSEPH['’]?s\b", "St. Joseph's", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bHODI\b", "HOD", cleaned)
    return cleaned


def _run_winocr(file_path: Path) -> str:
    img = Image.open(str(file_path))
    future = OCR_EXECUTOR.submit(winocr.recognize_pil_sync, img)
    res = future.result(timeout=30)
    return res.get("text", "") if isinstance(res, dict) else ""


def _run_rapidocr(file_path: Path) -> str:
    global _RAPIDOCR_ENGINE
    if _RAPIDOCR_ENGINE is None:
        _RAPIDOCR_ENGINE = RapidOCR()
    result, _ = _RAPIDOCR_ENGINE(str(file_path))
    if not result:
        return ""
    return " ".join([line[1] for line in result if len(line) >= 2 and line[1]])


def _run_tesseract(file_path: Path) -> str:
    img = Image.open(str(file_path))
    return pytesseract.image_to_string(img)


def extract_text_from_file(file_path: Path) -> str:
    """Extracts raw text from PDF documents or images using cross-platform OCR + caching."""
    cache_key = (str(file_path.resolve()), file_path.stat().st_mtime)
    if cache_key in TEXT_CACHE:
        return TEXT_CACHE[cache_key]

    ext = file_path.suffix.lower()

    if ext == ".pdf" and PYPDF_AVAILABLE:
        try:
            reader = pypdf.PdfReader(str(file_path))
            full_text = ""
            for page in reader.pages[:3]:
                text = page.extract_text() or ""
                full_text += " " + text
            cleaned = clean_ocr_text(full_text)
            if len(cleaned) >= 15:
                TEXT_CACHE[cache_key] = cleaned
                return cleaned
        except Exception as e:
            log.warning(f"PDF extraction error on {file_path.name}: {e}")

    if ext in {".png", ".jpg", ".jpeg", ".webp"} and OCR_AVAILABLE:
        backends = []
        if WINOCR_AVAILABLE:
            backends.append(("Windows OCR", _run_winocr))
        if RAPIDOCR_AVAILABLE:
            backends.append(("RapidOCR", _run_rapidocr))
        if TESSERACT_AVAILABLE:
            backends.append(("Tesseract OCR", _run_tesseract))

        for backend_name, runner in backends:
            try:
                log.info(f"🔍 Reading certificate text with {backend_name} from: {file_path.name}...")
                raw = runner(file_path)
                cleaned = clean_ocr_text(raw)
                if cleaned:
                    log.info(f"   ✅ {backend_name} read {len(cleaned)} characters from {file_path.name}.")
                    TEXT_CACHE[cache_key] = cleaned
                    return cleaned
                else:
                    log.warning(f"   ⚠️ {backend_name} returned empty text for {file_path.name}.")
            except Exception as e:
                log.warning(f"   ⚠️ {backend_name} error on {file_path.name}: {e}")

    TEXT_CACHE[cache_key] = ""
    return ""


def parse_certificate_info(raw_text: str):
    """Universal parser for course/event title and organizing body across any certificate."""
    if not raw_text or len(raw_text.strip()) < 10:
        return None, None

    cleaned = re.sub(r"\s+", " ", raw_text).strip()
    title = None
    organizer = None

    # 1. Quoted title: "..." or '...' or “...” or ‘...’
    qm = re.search(r'["“\'‘]([^"”\'’]{4,90})["”\'’]', cleaned)
    if qm:
        title = qm.group(1).strip()

    # 2. Fest / National Level Event: e.g. "ASTHRA 11.0", "TechFest 2026", "Hackathon 2026"
    if not title:
        fest_m = re.search(r'\b([A-Za-z0-9\.]+\s+\d+(?:\.\d+)?)\s*,\s*(?:a\s+)?national[- ]level', cleaned, re.IGNORECASE)
        if fest_m:
            title = fest_m.group(1).strip()
        else:
            asthra_m = re.search(r'ASTHRA\s*\d+(?:\.\d+)?', cleaned, re.IGNORECASE)
            if asthra_m:
                title = asthra_m.group(0).upper()

    # 3. Industry certification headline (AWS / Google Cloud / Microsoft / Cisco / CompTIA)
    if not title:
        cert_head = re.search(r'\b((?:AWS\s+Certified|Google\s+Cloud\s+Certified|Microsoft\s+Certified|Cisco\s+Certified|CompTIA|Certified\s+Ethical\s+Hacker)[A-Za-z0-9\s\-]+?)(?:\s+awarded|\s+this|\s+on|\s+-|\.|$)', cleaned, re.IGNORECASE)
        if cert_head:
            title = cert_head.group(1).strip()

    # 4. Course completion phrases (Coursera, Udemy, NPTEL, edX, etc.)
    if not title:
        comp_m = re.search(
            r'(?:successfully\s+completing|successfully\s+completed|has\s+completed)\s+(?:the\s+course\s+|the\s+program\s+|\d+\s+total\s+hours\s+of\s+)?([^,\.\n]{4,85}?)(?:\s+an\s+online|\s+online\s+course|\s+with\s+a\s+consolidated|\s+authorized\s+by|\s+offered\s+through|\s+on\s+(?:Coursera|Udemy|edX|NPTEL|LinkedIn|FutureLearn)\b|\s+held|\s+organized|\.|$|\s+on\s+[A-Za-z]+\s+\d)',
            cleaned,
            re.IGNORECASE,
        )
        if comp_m:
            title = comp_m.group(1).strip()

    # 5. Participated in webinar / technical talk / workshop / session:
    if not title:
        part_m = re.search(r'(?:participated\s+in|participating\s+in)\s+(?:a\s+|an\s+|the\s+)?(?:technical\s+talk|webinar|workshop|online\s+session|session|bootcamp|seminar|course)?\s*(?:on|in|titled|for)?\s+([^,\.\n]{4,85}?)(?:\s+organized\s+by|\s+conducted\s+by|\s+held\s+on|\s*,?\s*with\s+(?:ms|mr|dr|prof)\b|\s+on\s+\d|\.|$|,)', cleaned, re.IGNORECASE)
        if part_m:
            title = part_m.group(1).strip()

    # 6. Session / Webinar / Workshop / Talk on ...
    if not title:
        sess_m = re.search(r'(?:webinar|technical\s+talk|online\s+session|session|workshop|course|training|event|fest|conference|bootcamp)\s+(?:on|titled|for|in)\s+([^,\.\n]{4,85}?)(?:\s+held|\s+organized|\s+conducted|\s+offered|\s+with\s+(?:dr|prof|mr|ms|mrs)\b|\s+on\s+\d|\.|$|,)', cleaned, re.IGNORECASE)
        if sess_m:
            title = sess_m.group(1).strip()

    # 7. Contributing to / Contributions to
    if not title:
        cont_m = re.search(r'(?:contributing\s+to|contributions\s+to|awarded\s+for)\s+([^,\.\n]{4,85}?)(?:\s+held|\s+organized|\s+conducted|\s+a\s+national|\.|$|,)', cleaned, re.IGNORECASE)
        if cont_m:
            title = cont_m.group(1).strip()

    # --- Organizer Extraction ---
    phrase_org = None
    om = re.search(
        r'(?:organized\s+by|conducted\s+by|offered\s+by|hosted\s+by|authorized\s+by)\s+(?:the\s+)?([^.\n]+?)(?:\s+(?:MR|Dr|Prof|Ms|Mrs|Chair|Counselor|President|Advisor|HOD|Faculty)\b|\s*,\s*with\s+(?:ms|mr|dr|prof)\b|\s+with\s+(?:ms|mr|dr|prof)\b|\s+and\s+offered\s+through|\s+held\s+on|\s*,?\s*on\s+\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+|\.|$)',
        cleaned,
        re.IGNORECASE
    )
    if om:
        cand = om.group(1).strip(" ,.-")
        if len(cand) >= 3 and not re.search(r'\b(session|talk|fest)\b', cand, re.IGNORECASE):
            phrase_org = cand

    known_org = None
    for known in [
        "IEEE Robotics and Automation Society", "IEEE Power & Energy Society",
        "IEEE Computer Society", "IEEE PES SBC SJCET", "IEEE PES", "IEEE RAS", "IEEE",
        "DeepLearning.AI", "Google Cloud", "Amazon Web Services", "AWS", "Microsoft",
        "Coursera", "Udemy", "edX", "NPTEL", "Harvard", "Stanford", "MIT"
    ]:
        if re.search(r'\b' + re.escape(known) + r'\b', cleaned, re.IGNORECASE):
            known_org = known
            break

    college_clean = None
    if re.search(r"St\.?\s*Joseph'?s", cleaned, re.IGNORECASE):
        college_clean = "St. Joseph's College of Engineering and Technology (SJCET), Palai"
    else:
        coll_m = re.search(r'([A-Za-z\s\.\']+(?:College\s+of\s+Engineering|Institute\s+of\s+Technology|University)[A-Za-z\s\(\),]+?)(?:\s+held|\s+on|\.|$)', cleaned, re.IGNORECASE)
        if coll_m:
            college_clean = coll_m.group(1).strip(" ,.-")

    if phrase_org:
        organizer = phrase_org
    elif known_org:
        organizer = known_org
    elif college_clean:
        organizer = college_clean

    # Clean and properly case title
    if title:
        title = re.sub(r'["“\'‘”’]', '', title).strip(" ,.-")
        words = []
        for w in title.split():
            w_upper = w.upper()
            w_lower = w.lower()
            if w_upper in PRESERVE_UPPER:
                words.append(w_upper)
            elif w_lower in {"in", "on", "for", "and", "of", "to", "the", "with", "a", "an", "at", "by", "as"}:
                words.append(w_lower)
            else:
                words.append(w.capitalize())
        title = " ".join(words)

    return title, organizer


def get_relevant_hashtags(title: str, base_tags: list, raw_text: str = "") -> list:
    tags = list(base_tags)
    combined = (title + " " + raw_text).lower()
    for keyword, kw_tags in TOPIC_HASHTAGS.items():
        if keyword in combined:
            for t in kw_tags:
                if t not in tags:
                    tags.append(t)
    return tags[:9]


MONTH_NAMES = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}


def extract_issue_date_and_credential(raw_text: str) -> dict:
    """Extracts issue month, issue year, credential ID, credential URL, speaker, and score from OCR text."""
    cleaned = clean_ocr_text(raw_text)
    issue_month = None
    issue_year = None
    credential_id = None
    credential_url = None

    # 1. Explicit Month + Year patterns (e.g. "October, 2026", "July 2026", "September 17 and 18, ... 2026")
    month_pattern = r"\b(January|February|March|April|May|June|July|August|September|Sept|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b"
    m_date = re.search(
        month_pattern + r"[\s,\.\-A-Za-z0-9]{0,55}?\b(20\d{2})\b",
        cleaned,
        re.IGNORECASE,
    )
    if m_date:
        issue_month = MONTH_NAMES.get(m_date.group(1).lower())
        issue_year = int(m_date.group(2))
    else:
        m_only_year = re.search(r"\b(20\d{2})\b", cleaned)
        if m_only_year:
            issue_year = int(m_only_year.group(1))
        m_only_month = re.search(month_pattern, cleaned, re.IGNORECASE)
        if m_only_month:
            issue_month = MONTH_NAMES.get(m_only_month.group(1).lower())

    # 2. Credential URL
    url_m = re.search(r"(https?://[^\s,]+)", cleaned, re.IGNORECASE)
    if url_m:
        credential_url = url_m.group(1).rstrip(".")

    # 3. Credential ID
    id_m = re.search(
        r"(?:credential\s*(?:id|no|number|#)|certificate\s*(?:id|no|number|#)|verify\s*code)\s*[:#\-]?\s*([A-Za-z0-9\-_]{5,40})",
        cleaned,
        re.IGNORECASE,
    )
    if id_m:
        credential_id = id_m.group(1).strip()

    return {
        "issue_month": issue_month,
        "issue_year": issue_year,
        "credential_id": credential_id,
        "credential_url": credential_url,
    }


def generate_ai_caption_with_gemini(
    raw_text: str,
    title: str,
    organizer: str,
    roles: list,
    tags_str: str,
    tone: str,
    is_bundle: bool,
    config: dict,
) -> str | None:
    """Optionally calls Gemini API to polish OCR-derived LinkedIn captions. Returns None if unavailable."""
    api_key = os.environ.get("GEMINI_API_KEY") or config.get("gemini_api_key", "")
    if not api_key:
        return None

    model = config.get("gemini_model", "gemini-2.5-flash")
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    tone_guide = {
        "professional": "Confident, warm, polished professional LinkedIn post with 3 concise bullet takeaways and suitable emojis.",
        "concise": "Short, punchy, scannable 3-5 line LinkedIn update with 2-3 emojis and zero fluff.",
        "storytelling": "Engaging, reflective storytelling LinkedIn post highlighting growth, gratitude, and collaboration.",
    }.get(tone, "Polished professional LinkedIn post with bullet takeaways.")

    bundle_note = (
        f"This post bundles {len(roles) if roles else 'multiple'} related certificates together. Roles/teams: {', '.join(roles)}."
        if is_bundle
        else "This is a single certificate post."
    )

    prompt = (
        f"Write a LinkedIn post caption based ONLY on the facts below (do not invent institutions, skills, or names not supported by the certificate text).\n"
        f"Tone: {tone_guide}\n"
        f"Bundle info: {bundle_note}\n"
        f"Detected Title: {title}\n"
        f"Detected Organizer: {organizer or 'N/A'}\n"
        f"OCR Text:\n{raw_text[:2000]}\n\n"
        f"End the post with these hashtags:\n{tags_str}\n"
        f"Return ONLY the final LinkedIn caption text ready to paste (no markdown code fences, no preamble)."
    )

    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.6, "maxOutputTokens": 450},
    }).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        candidates = data.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join([p.get("text", "") for p in parts]).strip()
            if text:
                log.info(f"✨ Generated AI-polished caption ({tone} tone via {model}).")
                return text
    except Exception as e:
        log.warning(f"AI caption generation unavailable ({e}); using offline template fallback.")
    return None


def extract_certificate_features(file_path: Path) -> dict:
    """Universal feature extraction from OCR text: event, institution, roles, cert_type, dates, tokens."""
    text = extract_text_from_file(file_path)
    cleaned = clean_ocr_text(text)

    parsed_t, parsed_o = parse_certificate_info(cleaned)
    extra = extract_issue_date_and_credential(cleaned)

    # Roles / Teams
    roles = []
    role_matches = re.findall(
        r'(?:member of the|as a member of the|team:?|role:?)\s+([A-Za-z\s]+?(?:team|coordinator|volunteer|lead|committee))',
        cleaned,
        re.IGNORECASE
    )
    for rm in role_matches:
        r_clean = rm.strip().title()
        if r_clean not in roles:
            roles.append(r_clean)

    # Cert Type
    cert_type = "Certificate"
    for pattern, label in [
        (r"certificate of gratitude", "Certificate of Gratitude"),
        (r"certificate of appreciation", "Certificate of Appreciation"),
        (r"certificate of participation", "Certificate of Participation"),
        (r"certificate of completion", "Certificate of Completion"),
        (r"certificate of merit", "Certificate of Merit"),
        (r"certificate of achievement", "Certificate of Achievement"),
        (r"certificate of internship", "Certificate of Internship"),
        (r"certificate of recognition", "Certificate of Recognition"),
    ]:
        if re.search(pattern, cleaned, re.IGNORECASE):
            cert_type = label
            break

    # Words for clustering (exclude stopwords and common certificate filler words)
    stop_words = {
        "certificate", "certify", "hereby", "proudly", "presented", "awarded", "this",
        "that", "with", "from", "date", "sign", "signature", "held", "conducted",
        "organized", "branch", "chapter", "coordinator", "advisor", "counselor",
        "head", "department", "the", "and", "for", "has", "been", "was"
    }
    raw_words = set(re.findall(r'\b[a-zA-Z0-9]{3,}\b', cleaned.lower()))
    sig_words = raw_words - stop_words

    return {
        "file_path": file_path,
        "filename": file_path.name,
        "event": parsed_t,
        "institution": parsed_o,
        "roles": roles,
        "cert_type": cert_type,
        "issue_month": extra["issue_month"],
        "issue_year": extra["issue_year"],
        "credential_id": extra["credential_id"],
        "credential_url": extra["credential_url"],
        "words": sig_words,
        "raw_text": cleaned
    }


def _apply_tone_template(title: str, issuer_phrase: str, tags_str: str, tone: str, config: dict) -> str:
    if tone == "concise":
        return (
            f"🎓 Completed **{title}**{issuer_phrase}!\n\n"
            f"Grateful for the hands-on learning and new skills gained along the way. 🚀\n\n"
            f"{tags_str}"
        )
    if tone == "storytelling":
        return (
            f"🌟 Every learning milestone opens a new perspective — thrilled to share **{title}**{issuer_phrase}!\n\n"
            f"Taking time to explore concepts deeply, learn from practitioners, and connect theory with real-world engineering "
            f"keeps the curiosity alive. Grateful to everyone supporting this journey! 💡🚀\n\n"
            f"{tags_str}"
        )
    templates = config.get("caption_templates", [])
    template = random.choice(templates) if templates else "🎓 Proud to have completed **{title}**{issuer_phrase}!\n\n{tags}"
    return template.format(
        title=title,
        issuer_phrase=issuer_phrase,
        tags=tags_str
    )


def generate_post_content_for_item(item: BatchItem, config: dict, custom_captions: dict, use_ai: bool = None, tone: str = None):
    # Check custom captions by item name or individual file names
    if item.name in custom_captions:
        entry = custom_captions[item.name]
        return entry.get("title", item.name), entry.get("caption")

    for f in item.files:
        if f.name in custom_captions:
            entry = custom_captions[f.name]
            return entry.get("title", clean_title_from_filename(f.name)), entry.get("caption")

    # Extract features for all files in this item
    item_features = [extract_certificate_features(f) for f in item.files]
    item.features = item_features

    # Combine text and tokens
    combined_raw_text = " ".join([ft["raw_text"] for ft in item_features])
    all_roles = []
    all_events = []
    all_insts = []
    all_types = []

    for ft in item_features:
        for r in ft["roles"]:
            if r not in all_roles:
                all_roles.append(r)
        if ft["event"] and ft["event"] not in all_events:
            all_events.append(ft["event"])
        if ft["institution"] and ft["institution"] not in all_insts:
            all_insts.append(ft["institution"])
        if ft["cert_type"] not in all_types:
            all_types.append(ft["cert_type"])

    parsed_t, parsed_o = parse_certificate_info(combined_raw_text)
    event = all_events[0] if all_events else (parsed_t if parsed_t else clean_title_from_filename(item.files[0].name))
    institution = all_insts[0] if all_insts else parsed_o
    inst_phrase = f" at {institution}" if institution else ""

    base_tags = config.get("default_tags", [])
    all_tags = get_relevant_hashtags(event, base_tags, combined_raw_text)
    tags_str = " ".join(all_tags[:9])

    ai_active = config.get("ai_enabled", False) if use_ai is None else use_ai
    active_tone = (tone or config.get("ai_tone", "professional")).lower()
    is_bundle = len(item.files) > 1

    if ai_active:
        ai_caption = generate_ai_caption_with_gemini(
            raw_text=combined_raw_text,
            title=event,
            organizer=institution,
            roles=all_roles,
            tags_str=tags_str,
            tone=active_tone,
            is_bundle=is_bundle,
            config=config,
        )
        if ai_caption:
            return event, ai_caption

    # --- BUNDLE CAPTION LOGIC ---
    if is_bundle:
        type_str = "Certificates"
        if all_types:
            first_t = all_types[0]
            if "gratitude" in first_t.lower():
                type_str = "Certificates of Gratitude"
            elif "appreciation" in first_t.lower():
                type_str = "Certificates of Appreciation"
            elif "participation" in first_t.lower():
                type_str = "Certificates of Participation"
            elif "completion" in first_t.lower():
                type_str = "Certificates of Completion"
            elif "merit" in first_t.lower():
                type_str = "Certificates of Merit"

        if all_roles:
            role_bullets = "\n".join([f"✅ **{r}**" for r in all_roles])
            caption = (
                f"✨ Proud to receive these {type_str} for contributing to **{event}**{inst_phrase}!\n\n"
                f"Grateful for the opportunity to have contributed across key teams:\n"
                f"{role_bullets}\n\n"
                f"A huge thank you to the faculty advisors, coordinators, and the entire team "
                f"for making {event} such an impactful and memorable experience. Looking forward to many more milestones ahead! 🚀🎪\n\n"
                f"{tags_str}"
            )
        else:
            event_subtitles = [ft["event"] for ft in item_features if ft["event"] and ft["event"] != event]
            if event_subtitles:
                bullets = "\n".join([f"✅ **{sub}**" for sub in event_subtitles])
                highlight_section = (
                    f"Earned credentials for:\n{bullets}\n\n"
                    f"Continuous learning is key to staying ahead. Proud of this milestone! 🚀"
                )
            else:
                highlight_section = (
                    f"Key Highlights & Takeaways:\n"
                    f"✅ Successfully accomplished program milestones and practical coursework\n"
                    f"✅ Gained comprehensive hands-on exposure and industry workflows\n"
                    f"✅ Prepared to apply these competencies to future technical challenges\n\n"
                    f"Continuous learning is key to staying ahead. Proud of this milestone! 🚀"
                )

            caption = (
                f"🎓 Delighted to share that I have earned multiple {type_str} for **{event}**{inst_phrase}!\n\n"
                f"{highlight_section}\n\n"
                f"{tags_str}"
            )
        return event, caption

    # --- SINGLE CERTIFICATE CAPTION LOGIC ---
    t, o = parse_certificate_info(combined_raw_text)
    title = t if t else event
    organizer = o if o else institution
    issuer_phrase = f" organized by {organizer}" if organizer else ""
    caption = _apply_tone_template(title, issuer_phrase, tags_str, active_tone, config)
    return title, caption


def wait_for_user_login(page):
    log.info("Checking LinkedIn login status...")
    page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
    time.sleep(3)

    is_feed = "/feed" in page.url
    start_post_button = page.locator("button[aria-label='Media'], button:has-text('Start a post'), button.share-box-feed-entry__trigger").first

    if is_feed and (start_post_button.is_visible(timeout=5000) or "/feed" in page.url):
        log.info("✅ You are logged in to LinkedIn!")
        return True

    print("\n" + "=" * 60)
    print("👉 LinkedIn login required!")
    print("Look at the browser window that just opened.")
    print("Log in to your account, then return here.")
    print("=" * 60)

    try:
        page.bring_to_front()
    except Exception:
        pass

    while True:
        try:
            if "/feed" in page.url or start_post_button.is_visible(timeout=2000):
                log.info("✅ Login verified! Feed detected.")
                time.sleep(2)
                return True
        except Exception:
            pass
        input("\n👉 Once you see your LinkedIn Feed, press [Enter] here in the console: ")
        if "/feed" in page.url or start_post_button.is_visible(timeout=3000):
            log.info("✅ Verified login! Browser session is saved.")
            return True


def open_post_modal(page):
    """Opens LinkedIn's share modal reliably using direct navigation or button clicks."""
    log.info("Opening post modal...")
    
    media_btn = page.locator("button[aria-label='Media']").first
    editor = page.locator("div[role='textbox']").first
    if media_btn.is_visible(timeout=1000) and editor.is_visible(timeout=1000):
        log.info("Post modal is already open.")
        return True

    try:
        page.goto("https://www.linkedin.com/feed/?shareActive=true", wait_until="domcontentloaded")
        time.sleep(3)
        if media_btn.is_visible(timeout=5000):
            log.info("Post modal opened successfully via feed parameter.")
            return True
    except Exception as e:
        log.debug(f"Direct shareActive attempt: {e}")

    feed_trigger_selectors = [
        "button.share-box-feed-entry__trigger",
        "button:has-text('Start a post')",
        "span:has-text('Start a post')",
        "div.share-box-feed-entry"
    ]
    for sel in feed_trigger_selectors:
        try:
            elem = page.locator(sel).first
            if elem.is_visible(timeout=1500):
                elem.click()
                time.sleep(2.5)
                if media_btn.is_visible(timeout=4000):
                    return True
        except Exception:
            continue

    print("\n👉 Please click 'Start a post' in the browser window now...")
    for _ in range(20):
        if media_btn.is_visible(timeout=1000):
            return True
        time.sleep(1)

    return False


def attach_certificates(page, file_paths: list[Path], title: str):
    """Attaches one or multiple certificate images/documents to the LinkedIn composer."""
    log.info(f"Attaching {len(file_paths)} certificate file(s)...")
    time.sleep(1)

    # Check if all are images or documents
    media_btn = page.locator("button[aria-label='Media']").first
    if not media_btn.is_visible(timeout=3000):
        media_btn = page.locator("button[aria-label*='media' i], button[aria-label*='photo' i]").first

    log.info(f"Clicking Media button to upload {len(file_paths)} certificate(s)...")
    with page.expect_file_chooser(timeout=7000) as fc_info:
        media_btn.click()
    fc = fc_info.value
    # Pass all file paths together
    fc.set_files([str(f.resolve()) for f in file_paths])
    log.info("Files uploaded to preview.")
    time.sleep(3.5)

    next_btn = page.locator("button:has-text('Next')").first
    if next_btn.is_visible(timeout=8000):
        log.info("Clicking 'Next' on image preview...")
        next_btn.click()
        time.sleep(2)
    else:
        log.info("(Next button not required or already transitioned)")


def set_post_text(page, caption: str):
    """Enters the full caption into LinkedIn's Lexical text editor."""
    log.info("Entering caption into LinkedIn composer...")
    copy_to_clipboard(caption)

    editor = page.locator("div[role='textbox']").first
    if editor.is_visible(timeout=5000):
        editor.click()
        time.sleep(0.5)
        page.keyboard.press("Control+A")
        time.sleep(0.2)
        page.keyboard.press("Backspace")
        time.sleep(0.2)
        page.keyboard.insert_text(caption)
        time.sleep(1)
        log.info("✅ Caption successfully entered into post editor.")
    else:
        log.warning("Could not focus text editor box automatically.")
        print("\n📋 Caption is in your clipboard! Click into the post box and press [Ctrl+V].\n")


def click_post_button(page, button_text: str = "Post"):
    """Clicks the primary action button ('Post' or 'Schedule') and waits for the modal to close."""
    post_btn = page.locator(f"button:has-text('{button_text}')").first
    if post_btn.is_visible(timeout=5000):
        if not post_btn.is_enabled():
            log.info(f"{button_text} button is currently disabled. Waiting 2 seconds...")
            time.sleep(2)
        if post_btn.is_enabled():
            post_btn.click()
            log.info(f"Clicked {button_text} button. Waiting for LinkedIn to finish...")
            try:
                post_btn.wait_for(state="detached", timeout=20000)
                log.info("Post modal closed successfully.")
            except Exception:
                time.sleep(5)
            return True
    return False


def stage_schedule_in_modal(page, target_dt: datetime) -> bool:
    """Opens LinkedIn's native schedule picker and configures target date/time."""
    log.info(f"📅 Scheduling post for: {target_dt.strftime('%Y-%m-%d %I:%M %p')}...")
    try:
        sched_btn = page.locator(
            "button[aria-label*='Schedule' i], button[aria-label*='schedule a post' i]"
        ).first
        if not sched_btn.is_visible(timeout=5000):
            log.warning("Could not locate LinkedIn Schedule (clock) button in composer.")
            return False

        sched_btn.click()
        time.sleep(1.5)

        # Fill Date input (LinkedIn commonly expects MM/DD/YYYY or YYYY-MM-DD depending on browser locale)
        date_input = page.locator(
            "input[aria-label*='Date' i], input[placeholder*='Date' i], input[id*='date' i]"
        ).first
        if date_input.is_visible(timeout=4000):
            date_str = target_dt.strftime("%m/%d/%Y")
            date_input.click()
            date_input.fill("")
            date_input.fill(date_str)
            date_input.press("Tab")
            time.sleep(0.5)

        # Fill / select Time
        time_str_12h = target_dt.strftime("%I:%M %p").lstrip("0")
        time_input = page.locator(
            "input[aria-label*='Time' i], input[placeholder*='Time' i], input[id*='time' i]"
        ).first
        time_select = page.locator("select[aria-label*='Time' i], select[id*='time' i]").first
        if time_select.is_visible(timeout=1500):
            try:
                time_select.select_option(label=time_str_12h)
            except Exception:
                pass
        elif time_input.is_visible(timeout=1500):
            time_input.click()
            time_input.fill("")
            time_input.fill(time_str_12h)
            time_input.press("Enter")
            time.sleep(0.5)

        next_btn = page.locator("button:has-text('Next')").first
        if next_btn.is_visible(timeout=4000) and next_btn.is_enabled():
            next_btn.click()
            time.sleep(1.5)
            log.info("✅ Schedule date/time configured in composer.")
            return True

        log.warning("Schedule 'Next' button was not enabled; please verify the date/time in browser.")
        return False
    except Exception as e:
        log.warning(f"Could not configure LinkedIn schedule automatically ({e}).")
        return False


def add_certification_to_profile(page, title: str, organizer: str, features: dict, review_mode: bool = True) -> bool:
    """Opens LinkedIn Profile 'Add license or certification' modal and pre-fills extracted OCR metadata."""
    log.info(f"🏅 Adding '{title}' to LinkedIn Profile → Licenses & Certifications...")
    try:
        page.goto("https://www.linkedin.com/in/me/edit/forms/certification/new/", wait_until="domcontentloaded")
        time.sleep(3)

        name_input = page.locator(
            "input[id*='name' i], input[aria-label*='Name' i], input[placeholder*='Microsoft' i]"
        ).first
        if not name_input.is_visible(timeout=6000):
            log.warning("Could not locate 'Name' field on Add Certification form.")
            return False

        name_input.click()
        name_input.fill(title[:100])
        time.sleep(0.4)

        if organizer:
            org_input = page.locator(
                "input[id*='company' i], input[id*='organization' i], input[aria-label*='Issuing organization' i]"
            ).first
            if org_input.is_visible(timeout=3000):
                org_input.click()
                org_input.fill(organizer[:100])
                time.sleep(1.2)
                # Try picking first LinkedIn company typeahead option if offered
                option = page.locator("div[role='listbox'] div[role='option']").first
                try:
                    if option.is_visible(timeout=1500):
                        option.click()
                        time.sleep(0.3)
                except Exception:
                    pass

        issue_month = features.get("issue_month") if features else None
        issue_year = features.get("issue_year") if features else None

        if issue_month:
            month_sel = page.locator("select[id*='start' i][id*='month' i], select[aria-label*='Month' i]").first
            try:
                if month_sel.is_visible(timeout=1500):
                    month_sel.select_option(str(issue_month))
            except Exception:
                pass

        if issue_year:
            year_sel = page.locator("select[id*='start' i][id*='year' i], select[aria-label*='Year' i]").first
            try:
                if year_sel.is_visible(timeout=1500):
                    year_sel.select_option(str(issue_year))
            except Exception:
                pass

        cred_id = features.get("credential_id") if features else None
        if cred_id:
            cid_input = page.locator("input[id*='licenseNumber' i], input[aria-label*='Credential ID' i]").first
            try:
                if cid_input.is_visible(timeout=1500):
                    cid_input.fill(cred_id)
            except Exception:
                pass

        cred_url = features.get("credential_url") if features else None
        if cred_url:
            curl_input = page.locator("input[id*='url' i], input[aria-label*='Credential URL' i]").first
            try:
                if curl_input.is_visible(timeout=1500):
                    curl_input.fill(cred_url)
            except Exception:
                pass

        save_btn = page.locator("button:has-text('Save')").first
        if review_mode:
            print("\n" + "=" * 55)
            print(f"🏅 PROFILE CERTIFICATION STAGED FOR: {title}")
            print("👉 Review the organization/date fields and click 'Save' in the browser,")
            print("   or press [Enter] in console to save automatically (or [s] to skip).")
            print("=" * 55)
            action = wait_for_user_approval_or_publish(page, primary_label="Save", allow_regen=False)
            if action == "published_in_browser":
                return True
            elif action == "post" and save_btn.is_visible(timeout=2000):
                save_btn.click()
                time.sleep(2.5)
                return True
            else:
                dismiss_modal(page)
                return False
        else:
            if save_btn.is_visible(timeout=3000) and save_btn.is_enabled():
                save_btn.click()
                time.sleep(2.5)
                log.info(f"✅ Added '{title}' to LinkedIn Profile Certifications.")
                return True
    except Exception as e:
        log.warning(f"Could not add certification to profile ({e}).")
    return False


def wait_for_user_approval_or_publish(page, primary_label: str = "Post", allow_regen: bool = True, timeout_seconds: int = 180):
    print("👉 Options:")
    print(f"   [Enter] in console (OR click blue '{primary_label}' in browser) -> Confirm")
    if allow_regen:
        print("   [r] in console -> Regenerate caption style")
    print("   [s] in console -> Skip")
    print("   [q] in console -> Quit script")

    post_btn = page.locator(f"button:has-text('{primary_label}')").first
    start_time = time.time()
    time.sleep(1)

    while time.time() - start_time < timeout_seconds:
        try:
            if not post_btn.is_visible():
                log.info(f"Detected '{primary_label}' completed directly in browser window!")
                return "published_in_browser"
        except Exception:
            return "published_in_browser"

        if msvcrt and msvcrt.kbhit():
            ch = msvcrt.getch()
            if ch in (b'\r', b'\n'):
                return "post"
            elif allow_regen and ch in (b'r', b'R'):
                return "regen"
            elif ch in (b's', b'S'):
                return "skip"
            elif ch in (b'q', b'Q'):
                return "quit"

        time.sleep(0.3)

    return "timeout"


def dismiss_modal(page):
    try:
        dismiss_btn = page.locator("button[aria-label='Dismiss']").first
        if dismiss_btn.is_visible(timeout=2000):
            dismiss_btn.click()
            time.sleep(1)
            discard_btn = page.locator("button:has-text('Discard')").first
            if discard_btn.is_visible(timeout=2000):
                discard_btn.click()
                time.sleep(1)
    except Exception:
        pass


def launch_browser_context(p):
    user_dir = str(USER_DATA_DIR)
    for channel in [None, "msedge"]:
        try:
            kwargs = {
                "user_data_dir": user_dir,
                "headless": False,
                "args": ["--start-maximized", "--no-sandbox"],
                "viewport": None
            }
            if channel:
                kwargs["channel"] = channel
            return p.chromium.launch_persistent_context(**kwargs)
        except Exception as e:
            if channel == "msedge":
                raise e
            continue
    raise RuntimeError("Failed to launch browser.")


def mark_item_as_posted(
    item: BatchItem,
    title: str,
    posted_log: dict,
    cert_dir: Path,
    scheduled_for: str = None,
    added_to_profile: bool = False,
):
    """Records files + SHA-256 hashes in posted_log.json and moves them to certificates/posted/."""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    posted_folder = cert_dir / "posted"
    posted_folder.mkdir(parents=True, exist_ok=True)

    for file_path in item.files:
        filename = file_path.name
        try:
            file_hash = compute_file_hash(file_path)
        except Exception:
            file_hash = None

        entry = {
            "timestamp": timestamp,
            "title": title,
        }
        if file_hash:
            entry["sha256"] = file_hash
        if scheduled_for:
            entry["scheduled_for"] = scheduled_for
        if added_to_profile:
            entry["added_to_profile"] = True

        posted_log[filename] = entry
        dest = posted_folder / filename
        if dest.exists():
            dest.unlink()
        try:
            shutil.move(str(file_path), str(dest))
            log.info(f"📁 Moved {filename} to {posted_folder.name}/")
        except Exception as e:
            log.debug(f"Could not move file to posted folder: {e}")

    save_posted_log(posted_log)

    if item.is_folder and item.folder_path and item.folder_path.exists():
        try:
            remaining = list(item.folder_path.iterdir())
            if not remaining:
                item.folder_path.rmdir()
        except Exception:
            pass


def build_queue(cert_dir: Path, posted_log: dict, bundle_all: bool = False) -> list[BatchItem]:
    """
    Intelligently builds the posting queue:
    1. Checks both filenames AND SHA-256 content hashes to skip duplicates.
    2. Subfolders inside certificates/ are bundled.
    3. If bundle_all is True: bundles all loose files together.
    4. Otherwise auto-clusters related loose files via OCR similarity.
    """
    queue = []
    backfill_posted_hashes(cert_dir, posted_log)
    known_hashes = get_known_hashes(posted_log)

    # 1. Check for manual subfolders
    for item in cert_dir.iterdir():
        if item.is_dir() and item.name.lower() != "posted":
            folder_files = [
                f for f in item.iterdir()
                if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS and not is_file_posted(f, posted_log, known_hashes)
            ]
            if folder_files:
                queue.append(BatchItem(
                    name=f"Folder Bundle: {item.name}",
                    files=folder_files,
                    is_folder=True,
                    folder_path=item
                ))

    # 2. Check for loose files
    loose_files = [
        f for f in cert_dir.iterdir()
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS and not is_file_posted(f, posted_log, known_hashes)
    ]

    if not loose_files:
        return queue

    if bundle_all:
        log.info(f"Manual bundle requested for {len(loose_files)} certificates. Scanning certificate features...")
        file_features = [extract_certificate_features(f) for f in loose_files]
        detected_events = [ft["event"] for ft in file_features if ft["event"]]
        event_label = detected_events[0] if detected_events else f"{len(loose_files)} certificates"
        queue.append(BatchItem(
            name=f"Bundle: {event_label} ({len(loose_files)} certs)",
            files=loose_files,
            is_folder=False
        ))
        return queue

    # 3. Automatic Clustering for Loose Files
    log.info("Analyzing certificate contents with OCR to auto-detect bundles...")
    file_features = [extract_certificate_features(f) for f in loose_files]
    
    clusters = []
    visited = set()

    for i, ft_i in enumerate(file_features):
        if i in visited:
            continue
        cluster = [ft_i]
        visited.add(i)

        for j in range(i + 1, len(file_features)):
            if j in visited:
                continue
            ft_j = file_features[j]

            # Check 1: Same event name
            same_event = False
            if ft_i["event"] and ft_j["event"]:
                ei = ft_i["event"].lower()
                ej = ft_j["event"].lower()
                same_event = (ei == ej) or (ei in ej) or (ej in ei)

            # Check 2: Word token overlap (Jaccard similarity)
            inter = ft_i["words"].intersection(ft_j["words"])
            union = ft_i["words"].union(ft_j["words"])
            sim = len(inter) / len(union) if union else 0

            # Match condition:
            is_related = same_event or (sim > 0.40 and ft_i["institution"] and ft_i["institution"] == ft_j["institution"])

            if is_related:
                cluster.append(ft_j)
                visited.add(j)

        clusters.append(cluster)

    # Convert clusters to BatchItems
    for cl in clusters:
        cluster_files = [ft["file_path"] for ft in cl]
        if len(cluster_files) > 1:
            event_name = cl[0]["event"] or "Program"
            queue.append(BatchItem(
                name=f"Auto-Bundle: {event_name} ({len(cluster_files)} certs)",
                files=cluster_files,
                is_folder=False
            ))
            file_names = ", ".join([f.name for f in cluster_files])
            log.info(f"✨ Auto-detected Bundle ({len(cluster_files)} files): {event_name} -> [{file_names}]")
        else:
            queue.append(BatchItem(
                name=cluster_files[0].name,
                files=cluster_files,
                is_folder=False
            ))

    return queue


def main():
    parser = argparse.ArgumentParser(description="LinkedIn Certificate Auto-Poster")
    parser.add_argument("--login", action="store_true", help="Open the browser to log in to LinkedIn and save session")
    parser.add_argument("--bundle", action="store_true", help="Post all certificates in the folder TOGETHER in a single post")
    parser.add_argument("--auto", action="store_true", help="Post automatically without asking for manual confirmation per certificate")
    parser.add_argument("--delay", type=int, help="Delay in seconds between posts in auto mode")
    parser.add_argument("--schedule", action="store_true", help="Schedule posts on LinkedIn (1 per interval days) instead of publishing immediately")
    parser.add_argument("--schedule-hour", type=int, help="Hour of day (0-23) for scheduled posts (default: 9)")
    parser.add_argument("--schedule-days", type=int, help="Days between scheduled posts (default: 1)")
    parser.add_argument("--add-profile", action="store_true", help="Also add each credential to Profile -> Licenses & Certifications")
    parser.add_argument("--ai", action="store_true", help="Use Gemini AI to polish captions (requires GEMINI_API_KEY or config key)")
    parser.add_argument("--tone", choices=["professional", "concise", "storytelling"], help="Caption tone style")
    parser.add_argument("--dir", type=str, help="Custom folder containing certificates")
    args = parser.parse_args()

    config = load_config()
    review_mode = not args.auto if args.auto else config.get("review_mode", True)
    delay_between_posts = args.delay if args.delay else config.get("delay_between_posts_seconds", 45)
    schedule_mode = args.schedule
    schedule_hour = args.schedule_hour if args.schedule_hour is not None else config.get("schedule_hour", 9)
    schedule_days = args.schedule_days if args.schedule_days is not None else config.get("schedule_interval_days", 1)
    add_profile_mode = args.add_profile or config.get("add_to_profile", False)
    use_ai = args.ai or config.get("ai_enabled", False)
    active_tone = args.tone or config.get("ai_tone", "professional")
    
    cert_dir_str = args.dir if args.dir else config.get("certificates_dir", "./certificates")
    cert_dir = Path(cert_dir_str)
    if not cert_dir.is_absolute():
        cert_dir = BASE_DIR / cert_dir

    if not cert_dir.exists():
        cert_dir.mkdir(parents=True, exist_ok=True)
        log.info(f"Created folder: {cert_dir}")

    posted_log = load_posted_log()
    custom_captions = load_custom_captions()

    queue = build_queue(cert_dir, posted_log, bundle_all=args.bundle)

    print("\n" + "=" * 60)
    print("🚀 LinkedIn Certificate Poster with Multi-Image Bundling & OCR")
    print(f"📁 Certificates folder: {cert_dir}")
    print(f"📊 Items in queue: {len(queue)}")
    for i, itm in enumerate(queue, 1):
        detected_t, _ = generate_post_content_for_item(itm, config, custom_captions, use_ai=use_ai, tone=active_tone)
        file_list = ", ".join([f.name for f in itm.files])
        print(f"   [{i}] {itm.name} ({len(itm.files)} file(s): {file_list})")
        print(f"       📌 Title: {detected_t}")
    print("=" * 60)

    if args.login:
        print("\n🌐 Starting browser for LinkedIn login...")
        with sync_playwright() as p:
            context = launch_browser_context(p)
            page = context.pages[0] if context.pages else context.new_page()
            try:
                wait_for_user_login(page)
                print("\n🎉 Your LinkedIn session is securely saved!")
                input("\nPress [Enter] to exit...")
            finally:
                context.close()
        return

    if not queue:
        print("\n✨ All certificates have already been posted!")
        print(f"📁 Archived files are in: {cert_dir / 'posted'}")
        print("👉 Drop new certificate files (or a folder with multiple certificates) and run again anytime!\n")
        return

    mode_parts = ["Manual Review" if review_mode else f"Auto ({delay_between_posts}s delay)"]
    if schedule_mode:
        mode_parts.append(f"Native Schedule (+{schedule_days}d @ {schedule_hour:02d}:00)")
    if add_profile_mode:
        mode_parts.append("Add to Profile")
    if use_ai:
        mode_parts.append(f"AI Polish ({active_tone})")
    print("⚙️ Mode: " + " | ".join(mode_parts))

    with sync_playwright() as p:
        log.info("Launching browser window...")
        context = launch_browser_context(p)
        page = context.pages[0] if context.pages else context.new_page()

        try:
            wait_for_user_login(page)

            for idx, item in enumerate(queue, start=1):
                title, caption = generate_post_content_for_item(
                    item, config, custom_captions, use_ai=use_ai, tone=active_tone
                )
                first_feat = getattr(item, "features", [{}])[0] if getattr(item, "features", None) else {}
                organizer = first_feat.get("institution")

                print(f"\n" + "-" * 55)
                print(f"[{idx}/{len(queue)}] Preparing: {item.name}")
                print(f"📎 Attached files: {', '.join([f.name for f in item.files])}")
                print(f"📌 Detected Title: {title}")
                print("-" * 55)

                if not open_post_modal(page):
                    log.error("Could not open post composer. Skipping this item.")
                    continue

                try:
                    attach_certificates(page, item.files, title)
                except Exception as e:
                    log.error(f"Error during file upload: {e}")

                try:
                    set_post_text(page, caption)
                except Exception as e:
                    log.error(f"Error entering caption: {e}")

                scheduled_for_str = None
                primary_btn_label = "Post"
                if schedule_mode:
                    base_day = datetime.now().replace(hour=schedule_hour, minute=0, second=0, microsecond=0)
                    target_dt = base_day + timedelta(days=idx * max(1, schedule_days))
                    if stage_schedule_in_modal(page, target_dt):
                        scheduled_for_str = target_dt.strftime("%Y-%m-%d %H:%M")
                        primary_btn_label = "Schedule"

                published = False

                if review_mode:
                    while True:
                        print("\n" + "=" * 55)
                        print(f"👀 POST & CAPTION STAGED IN BROWSER FOR: {item.name}")
                        if scheduled_for_str:
                            print(f"📅 Scheduled Target: {scheduled_for_str}")
                        print("📝 Caption preview:")
                        print(caption)
                        print("=" * 55)
                        print(f"💡 Tip: Click the blue '{primary_btn_label}' button in the browser, or press [Enter] here.")
                        action = wait_for_user_approval_or_publish(page, primary_label=primary_btn_label)

                        if action == "regen":
                            _, caption = generate_post_content_for_item(
                                item, config, custom_captions, use_ai=use_ai, tone=active_tone
                            )
                            set_post_text(page, caption)
                            continue
                        elif action == "quit":
                            log.info("User requested quit. Exiting...")
                            dismiss_modal(page)
                            return
                        elif action == "skip":
                            log.info(f"Skipping {item.name}...")
                            dismiss_modal(page)
                            time.sleep(2)
                            page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
                            break
                        elif action == "published_in_browser":
                            published = True
                            break
                        elif action == "post":
                            log.info(f"Submitting '{primary_btn_label}' now...")
                            if click_post_button(page, button_text=primary_btn_label):
                                published = True
                            else:
                                log.error(f"Failed to click {primary_btn_label} button automatically.")
                            break
                else:
                    log.info(f"Auto-submitting ({primary_btn_label})...")
                    if click_post_button(page, button_text=primary_btn_label):
                        published = True

                if published:
                    added_profile = False
                    if add_profile_mode:
                        added_profile = add_certification_to_profile(
                            page, title=title, organizer=organizer, features=first_feat, review_mode=review_mode
                        )

                    action_verb = "Scheduled" if scheduled_for_str else "Published"
                    log.info(f"✅ Successfully {action_verb}: {item.name}")
                    mark_item_as_posted(
                        item, title, posted_log, cert_dir,
                        scheduled_for=scheduled_for_str,
                        added_to_profile=added_profile,
                    )

                    if idx < len(queue):
                        next_item = queue[idx].name
                        if not review_mode:
                            wait_s = 5 if schedule_mode else delay_between_posts
                            log.info(f"⏳ Waiting {wait_s}s before next post: {next_item}...")
                            time.sleep(wait_s)
                        else:
                            log.info(f"⏳ Success! Staging next post ({idx+1}/{len(queue)}: {next_item}) in 4s...")
                            time.sleep(4)

                        try:
                            page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
                            time.sleep(2)
                        except Exception:
                            pass

            print("\n" + "=" * 60)
            print("🎉 Batch complete! All certificates in the queue have been processed.")
            print("=" * 60)

        finally:
            log.info("Closing browser...")
            context.close()


if __name__ == "__main__":
    main()
