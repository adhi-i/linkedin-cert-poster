import os
import re
import sys
import json
import time
import shutil
import random
import logging
import argparse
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
    import winocr
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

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


def extract_text_from_file(file_path: Path) -> str:
    """Extracts raw text from PDF documents or image files using OCR with worker thread & caching."""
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
            TEXT_CACHE[cache_key] = full_text
            return full_text
        except Exception as e:
            log.warning(f"PDF extraction error on {file_path.name}: {e}")

    if ext in {".png", ".jpg", ".jpeg", ".webp"} and OCR_AVAILABLE:
        try:
            log.info(f"🔍 Reading certificate text with OCR from: {file_path.name}...")
            img = Image.open(str(file_path))
            # Run OCR in isolated thread pool to prevent collisions with running event loops (e.g. Playwright)
            future = OCR_EXECUTOR.submit(winocr.recognize_pil_sync, img)
            res = future.result(timeout=30)
            text = res.get("text", "") if isinstance(res, dict) else ""
            if text:
                log.info(f"   ✅ OCR read {len(text)} characters from {file_path.name}.")
                TEXT_CACHE[cache_key] = text
                return text
            else:
                log.warning(f"   ⚠️ OCR returned empty text for {file_path.name}.")
        except Exception as e:
            log.warning(f"   ⚠️ Image OCR error on {file_path.name}: {e}")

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
        comp_m = re.search(r'(?:successfully\s+completing|successfully\s+completed|has\s+completed)\s+(?:the\s+course\s+|the\s+program\s+|\d+\s+total\s+hours\s+of\s+)?([^,\.\n]{4,85}?)(?:\s+an\s+online|\s+online\s+course|\s+with\s+a\s+consolidated|\s+authorized\s+by|\s+offered\s+through|\s+held|\s+organized|\.|$|\s+on\s+[A-Za-z]+\s+\d)', cleaned, re.IGNORECASE)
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


def extract_certificate_features(file_path: Path) -> dict:
    """Universal feature extraction from OCR text: event, institution, roles, cert_type, tokens."""
    text = extract_text_from_file(file_path)
    cleaned = re.sub(r"\s+", " ", text).strip()

    parsed_t, parsed_o = parse_certificate_info(cleaned)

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
        "words": sig_words,
        "raw_text": cleaned
    }


def generate_post_content_for_item(item: BatchItem, config: dict, custom_captions: dict):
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

    # --- BUNDLE CAPTION LOGIC ---
    if len(item.files) > 1:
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

    templates = config.get("caption_templates", [])
    template = random.choice(templates) if templates else "🎓 Proud to have completed **{title}**{issuer_phrase}!\n\n{tags}"
    caption = template.format(
        title=title,
        issuer_phrase=issuer_phrase,
        tags=tags_str
    )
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


def click_post_button(page):
    """Clicks the blue Post button to publish and waits for the modal to close."""
    post_btn = page.locator("button:has-text('Post')").first
    if post_btn.is_visible(timeout=5000):
        if not post_btn.is_enabled():
            log.info("Post button is currently disabled. Waiting 2 seconds...")
            time.sleep(2)
        if post_btn.is_enabled():
            post_btn.click()
            log.info("Clicked Post button. Waiting for LinkedIn to finish uploading...")
            try:
                post_btn.wait_for(state="detached", timeout=20000)
                log.info("Post modal closed successfully.")
            except Exception:
                time.sleep(5)
            return True
    return False


def wait_for_user_approval_or_publish(page, timeout_seconds=180):
    print("👉 Options:")
    print("   [Enter] in console (OR click blue 'Post' in browser) -> Publish")
    print("   [s] in console -> Skip this post")
    print("   [q] in console -> Quit script")

    post_btn = page.locator("button:has-text('Post')").first
    start_time = time.time()
    time.sleep(1)

    while time.time() - start_time < timeout_seconds:
        try:
            if not post_btn.is_visible():
                log.info("Detected post published directly in browser window!")
                return "published_in_browser"
        except Exception:
            return "published_in_browser"

        if msvcrt and msvcrt.kbhit():
            ch = msvcrt.getch()
            if ch in (b'\r', b'\n'):
                return "post"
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


def mark_item_as_posted(item: BatchItem, title: str, posted_log: dict, cert_dir: Path):
    """Records files in log and moves them to certificates/posted/ to permanently prevent duplicates."""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    posted_folder = cert_dir / "posted"
    posted_folder.mkdir(parents=True, exist_ok=True)

    for file_path in item.files:
        filename = file_path.name
        posted_log[filename] = {
            "timestamp": timestamp,
            "title": title
        }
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
    1. If bundle_all is True: bundles all loose files together.
    2. Subfolders inside certificates/ are bundled.
    3. For all loose unposted files:
       - Runs OCR feature extraction.
       - Compares certificates pairwise:
         - Same event name, or >50% word similarity with same institution:
           -> AUTOMATICALLY CLUSTERS THEM AS A BUNDLE ITEM!
         - Non-matching files:
           -> Kept as INDIVIDUAL posts!
    """
    queue = []
    posted_folder = cert_dir / "posted"

    # 1. Check for manual subfolders
    for item in cert_dir.iterdir():
        if item.is_dir() and item.name.lower() != "posted":
            folder_files = [
                f for f in item.iterdir()
                if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS and f.name not in posted_log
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
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS and f.name not in posted_log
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
    parser.add_argument("--dir", type=str, help="Custom folder containing certificates")
    args = parser.parse_args()

    config = load_config()
    review_mode = not args.auto if args.auto else config.get("review_mode", True)
    delay_between_posts = args.delay if args.delay else config.get("delay_between_posts_seconds", 45)
    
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
        detected_t, _ = generate_post_content_for_item(itm, config, custom_captions)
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

    print(f"⚙️ Mode: {'Manual Review per Post' if review_mode else f'Auto-Posting ({delay_between_posts}s delay)'}")

    with sync_playwright() as p:
        log.info("Launching browser window...")
        context = launch_browser_context(p)
        page = context.pages[0] if context.pages else context.new_page()

        try:
            wait_for_user_login(page)

            for idx, item in enumerate(queue, start=1):
                title, caption = generate_post_content_for_item(item, config, custom_captions)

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

                published = False

                if review_mode:
                    print("\n" + "=" * 55)
                    print(f"👀 POST & CAPTION STAGED IN BROWSER FOR: {item.name}")
                    print("📝 Caption preview:")
                    print(caption)
                    print("=" * 55)
                    print("💡 Tip: You can click the blue 'Post' button directly in the browser, or press [Enter] here.")
                    action = wait_for_user_approval_or_publish(page)

                    if action == "quit":
                        log.info("User requested quit. Exiting...")
                        dismiss_modal(page)
                        break
                    elif action == "skip":
                        log.info(f"Skipping {item.name}...")
                        dismiss_modal(page)
                        time.sleep(2)
                        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
                        continue
                    elif action == "published_in_browser":
                        published = True
                    elif action == "post":
                        log.info("Publishing post now...")
                        if click_post_button(page):
                            published = True
                        else:
                            log.error("Failed to click Post button automatically.")
                else:
                    log.info("Auto-publishing post...")
                    if click_post_button(page):
                        published = True

                if published:
                    log.info(f"✅ Successfully Published: {item.name}")
                    mark_item_as_posted(item, title, posted_log, cert_dir)

                    if idx < len(queue):
                        next_item = queue[idx].name
                        if not review_mode:
                            log.info(f"⏳ Waiting {delay_between_posts}s before next post: {next_item}...")
                            time.sleep(delay_between_posts)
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
