import base64
import json
import os
import urllib.request
from datetime import datetime
import pandas as pd
import logging
import warnings
import streamlit as st
import streamlit.components.v1 as components

warnings.filterwarnings("ignore", message=".*use_container_width.*")
logging.getLogger("streamlit").setLevel(logging.ERROR)

# ---------------------------------------------------------------------------
# PAGE CONFIGURATION & LOCAL DIRECTORY PATHS
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SLIDES_DIR = os.path.join(BASE_DIR, "slides")


def get_local_slides() -> list[str]:
    """Load all local extracted video frames from ./slides/ case-insensitively."""
    if not os.path.isdir(SLIDES_DIR):
        return []
    valid_exts = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
    return [
        os.path.join(SLIDES_DIR, f)
        for f in sorted(os.listdir(SLIDES_DIR))
        if f.lower().endswith(valid_exts)
    ]


LOCAL_SLIDES = get_local_slides()
# Use Slide #23 (0-indexed 22) as the page icon / featured archive thumbnail if present
SLIDE_23_PATH = LOCAL_SLIDES[22] if len(LOCAL_SLIDES) >= 23 else (LOCAL_SLIDES[0] if LOCAL_SLIDES else None)

st.set_page_config(
    page_title="Annaghmore 1982 | East Galway Oral History & Heritage Archive",
    page_icon=SLIDE_23_PATH if SLIDE_23_PATH else "☘️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

YOUTUBE_URL = "https://youtu.be/rCW7Jl41YdQ"
GDRIVE_AUDIO_FILE_ID = "1oGdKpch07Bm8IdyIN0LZO8_s-1K1XfLG"
GDRIVE_AUDIO_VIEW_URL = f"https://drive.google.com/file/d/{GDRIVE_AUDIO_FILE_ID}/view?usp=sharing"
GDRIVE_AUDIO_DIRECT_URL = f"https://drive.google.com/uc?export=download&id={GDRIVE_AUDIO_FILE_ID}"
GDRIVE_AUDIO_PREVIEW_URL = f"https://drive.google.com/file/d/{GDRIVE_AUDIO_FILE_ID}/preview"
GIT_AUDIO_FILE = os.path.join(BASE_DIR, "pat_archive_git.mp3")
CLEANED_AUDIO_FILE = os.path.join(BASE_DIR, "pat_cleaned_balanced.mp3")
GDRIVE_CACHED_AUDIO_FILE = os.path.join(BASE_DIR, "ref_images", "pat_archive_gdrive.mp3")
RAW_AUDIO_FILE = os.path.join(BASE_DIR, "improved.mp3")
SINGING_REF_FILE = os.path.join(BASE_DIR, "pat_singing_reference.wav")
LOCAL_VIDEO_FILE = os.path.join(BASE_DIR, "source_video.mp4")
REF_IMG_DIR = os.path.join(BASE_DIR, "ref_images")
COMMENTS_FILE = os.path.join(BASE_DIR, "feedback_comments.json")
IMAGE_LABELS_FILE = os.path.join(BASE_DIR, "image_annotations.json")
TRANSCRIPT_SUGGESTIONS_FILE = os.path.join(BASE_DIR, "transcript_suggestions.json")
COHERE_TRANSCRIPT_FILE = os.path.join(BASE_DIR, "cohere_transcript.json")

os.makedirs(REF_IMG_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------------------------
def timestamp_to_seconds(ts: str) -> int:
    """Convert HH:MM:SS or MM:SS timestamp string to integer seconds."""
    parts = [int(p) for p in ts.split(":")]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return 0


def seconds_to_timestamp(sec: int) -> str:
    """Convert integer seconds to HH:MM:SS string."""
    hours = sec // 3600
    minutes = (sec % 3600) // 60
    seconds = sec % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def compat_stretch_kwarg() -> dict:
    """Return Streamlit container width kwarg using width='stretch'."""
    return {"width": "stretch"}


def get_file_size_mb(path: str) -> str:
    """Return formatted file size in MB if file exists."""
    if os.path.exists(path):
        size_mb = os.path.getsize(path) / (1024 * 1024)
        return f"{size_mb:.1f} MB"
    return "Not found"


def fetch_gdrive_audio_if_needed(dest_path: str = GDRIVE_CACHED_AUDIO_FILE) -> str | None:
    """
    Download and cache the shared Google Drive audio file locally (handling Google Drive's
    large-file confirmation token) so HTML5 <audio> seeking & live transcript sync work smoothly.
    """
    if os.path.exists(dest_path) and os.path.getsize(dest_path) > 100_000:
        return dest_path

    import http.cookiejar
    import re as _re

    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    opener.addheaders = [("User-Agent", "Mozilla/5.0 (X11; Linux x86_64) EastGalwayArchive/1.0")]

    base_url = f"https://drive.google.com/uc?export=download&id={GDRIVE_AUDIO_FILE_ID}"
    try:
        with opener.open(base_url, timeout=20) as resp:
            ctype = resp.headers.get("Content-Type", "").lower()
            if "text/html" not in ctype:
                with open(dest_path, "wb") as out:
                    while True:
                        chunk = resp.read(1024 * 512)
                        if not chunk:
                            break
                        out.write(chunk)
                if os.path.exists(dest_path) and os.path.getsize(dest_path) > 100_000:
                    return dest_path
            else:
                html_body = resp.read().decode("utf-8", errors="ignore")
                confirm_match = _re.search(r'name="confirm"\s+value="([^"]+)"', html_body)
                uuid_match = _re.search(r'name="uuid"\s+value="([^"]+)"', html_body)
                if confirm_match:
                    confirm_val = confirm_match.group(1)
                    dl_url = f"https://drive.usercontent.google.com/download?id={GDRIVE_AUDIO_FILE_ID}&export=download&confirm={confirm_val}"
                    if uuid_match:
                        dl_url += f"&uuid={uuid_match.group(1)}"
                    with opener.open(dl_url, timeout=30) as resp2:
                        with open(dest_path, "wb") as out:
                            while True:
                                chunk = resp2.read(1024 * 512)
                                if not chunk:
                                    break
                                out.write(chunk)
                    if os.path.exists(dest_path) and os.path.getsize(dest_path) > 100_000:
                        return dest_path
    except Exception:
        if os.path.exists(dest_path):
            try:
                os.remove(dest_path)
            except OSError:
                pass
    return None


def get_image_data_uri(image_path: str) -> str:
    """Encode a local image file as a base64 data URI for HTML hero thumbnails."""
    if not image_path or not os.path.exists(image_path):
        return ""
    ext = os.path.splitext(image_path)[1].lower()
    mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
    try:
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except OSError:
        return ""


def load_image_annotations() -> dict:
    """Load user-edited image labels, categories, and visual inference notes."""
    if os.path.exists(IMAGE_LABELS_FILE):
        try:
            with open(IMAGE_LABELS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_image_annotation(image_key: str, title: str, category: str, visual_details: str, custom_image_url: str = "") -> None:
    """Save or update custom image label and visual details in image_annotations.json."""
    annotations = load_image_annotations()
    annotations[image_key] = {
        "title": title.strip(),
        "category": category.strip(),
        "visual_details": visual_details.strip(),
        "custom_image_url": custom_image_url.strip(),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    with open(IMAGE_LABELS_FILE, "w", encoding="utf-8") as f:
        json.dump(annotations, f, indent=2, ensure_ascii=False)


DEFAULT_TRANSCRIPT_EDITS = [
    {
        "timestamp": "00:15:25",
        "speaker": "Pat Mannion",
        "suggested_text": "No, they were down there abroad, and they were ambushed at Marles—at the graveyard, where they had ambushers, and we had bad rifles, we had none. We were there on the public road, and firing! Like a shooting range, they fired on the lorry, and they got nothing. The Tans jumped off the lorry and there was only a big drain off the side of the road, and they were safe in it.",
        "historical_note": "Ref: Ambush at Marles (Marless, near Moylough) graveyard & Military Archives MSPC Operation Record 'Activity in Moylough, Galway'.",
        "submitted_by": "Community Contributor",
        "applied": True,
        "submitted_at": "2026-12-15 06:28",
        "original_text": "No, they were down on the main road, and they were ambushed at Moylough—at the graveyard, where they had ambushers, and we had bad rifles, we had none. We were there on the public road, and firing! Like a shooting range, they fired on the lorry, and they got nothing. The Tans jumped off the lorry and there was only a big drain off the side of the road, and they were safe in it."
    },
    {
        "timestamp": "00:08:35",
        "speaker": "Pat Mannion",
        "suggested_text": "Was there another? We did a second one and tried to take it over one night. And one man went somewhere for petrol—there was no petrol in Moylough—and he came back with none. We wanted the petrol to set fire to the shed at the back of the barracks, where there wouldn't be water, so they'd come out and we'd see them. And the men were going to be in the wall, and we were to break out the front door, rush in, and get the arms. That's what we wanted. And we failed in that too.",
        "historical_note": "Ref: Second IRA night raid on Mountbellew Barracks (see Mountbellew Co. Roll MA/MSPC/RO/265, Capt. John Clancy of Moylough).",
        "submitted_by": "Community Contributor",
        "applied": True,
        "submitted_at": "2026-12-15 06:23",
        "original_text": "Was there another? We did a second one and tried to take it over one night. And one man went somewhere for petrol—there was no petrol in Moylough—and he came back with two tins. We wanted the petrol to set fire to the shed at the back of the barracks, where there wouldn't be water, so they'd come out and we'd see them. And the men were going to be in the wall, and we were to break out the front door, rush in, and get the arms. That's what we wanted. And we failed in that too."
    },
    {
        "timestamp": "00:04:33",
        "speaker": "Pat Mannion",
        "suggested_text": "However, they were coming out to Hughes's [pub] to have a drink, and we were arresting them and we put them in two garages. Two more would come out in maybe ten minutes' time, and we’d arrest them and put them in. And the men in the barracks thought they were having a great night outside! Two more came, and two more in, and finally we had about fourteen in the garage. And the station had gotten very weak at that time.",
        "historical_note": "Ref: Mountbellew town disarmament/arrest operation targeting RIC and Black and Tans outside Hughes's pub.",
        "submitted_by": "Community Contributor",
        "applied": True,
        "submitted_at": "2026-12-15 06:21",
        "original_text": "However, they were coming out to Hughes's [pub] to have a drink, and we were rushing them and we put them in two garages. Two more would come out in maybe ten minutes' time, and we’d rush them and put them in. And the men in the barracks thought they were having a great night outside! Two more came, and two more in, and finally we had about fourteen in the garage. And the station had gotten very weak at that time."
    },
    {
        "timestamp": "00:04:01",
        "speaker": "Pat Mannion",
        "suggested_text": "Every man in it voted for the treaty as it stood, on condition they’d get arms to fight. Well, after a month or maybe two, the whole brigade gathered at Mountbellew, and there wasn't room for them in the streets. And Mountbellew barracks had a strong garrison at that time—the RIC, the Black and Tans—they were very strong, too strong for us.",
        "historical_note": "Ref: Mountbellew RIC Barracks garrison (see RIC Compensation Claimants Register for Mountbellew 2nd District Inspector & constables).",
        "submitted_by": "Community Contributor",
        "applied": True,
        "submitted_at": "2026-12-15 06:19",
        "original_text": "Every man in his own part of the country as it stood, on condition they’d get arms to fight. Well, after a month or maybe two, the whole brigade gathered at Mountbellew, and there was a lot of room for them in the streets. And Mountbellew barracks had a strong garrison at that time—the RIC, the Black and Tans—they were very strong, too strong for us."
    },
    {
        "timestamp": "00:02:05",
        "speaker": "Pat Mannion",
        "suggested_text": "We got inside a forward wall, and of course, the back of the barracks... [overlapping radio/tape bleed: *I hate this* 'Choo-Choo Ch'Boogie'] ...six foot, maybe seven, and we all went in a few rooms a few guns, that's all we had, a few shotguns.",
        "historical_note": "",
        "submitted_by": "Community Contributor",
        "applied": True,
        "submitted_at": "2026-12-15 06:18",
        "original_text": "We got inside a forward wall, and of course, the back of the barracks... [overlapping radio/tape bleed: 'Choo-Choo Ch'Boogie'] ...six, maybe seven, and we all went in a few rooms—that's all we had, a few shotguns."
    },
    {
        "timestamp": "00:01:30",
        "speaker": "Pat Mannion",
        "suggested_text": "1922 then came along. We walked from here to Mountbellew, and we pulled up at Frankie Brogan’s house at the bridge, and met all our companions. And that house was occupied over by Joey Egan. We went down the back, crossed walls and through gardens. The night was dark, just pitch—you wouldn't see a hand before you, within a yard of you.",
        "historical_note": "Ref: Mobilization toward Mountbellew via Frankie Brogan's house at the bridge and Joey Egan's house (cf. MSP34REF2780).",
        "submitted_by": "Community Contributor",
        "applied": True,
        "submitted_at": "2026-12-15 06:15",
        "original_text": "Crown troops [soldiers] then came along. We walked from Athenry to Mountbellew, and we pulled up at Frankie Brogan’s house at the bridge, and met all our companions. And that house was occupied over by Joey Egan. We went down the back, crossed walls and through gardens. The night was dark, just pitch—you wouldn't see a hand before you, within a yard of you."
    },
    {
        "timestamp": "00:00:47",
        "speaker": "Pat Mannion",
        "suggested_text": "We had our own country, and we stood up and fought against it. And we were never united, and never since—because what is that saying? And the Tans came over, and you’re walking on the road, they’d pick you up, throw you up into a lorry, telling you something, and fire—shoot you—and then they’d say you were trying to escape.",
        "historical_note": "Ref: Summary shootings of suspects 'shot while trying to escape' during the 1920–1921 martial law period.",
        "submitted_by": "Community Contributor",
        "applied": True,
        "submitted_at": "2026-12-15 06:15",
        "original_text": "We had our own country, and we stood up and fought against it. And we were never too numerous, we were never too strong—because what is that saying? Any time they moved over, and you’re walking on the road, they’d pick you up, throw you up into a lorry, telling you something, and fire—shoot you—and then they’d say you were trying to escape."
    },
    {
        "timestamp": "00:00:47",
        "speaker": "Pat Mannion",
        "suggested_text": "We had our own country, and we stood up and fought against it. And we were never united, and never since—because what is that saying? Any the Tans came over, and you’re walking on the road, they’d pick you up, throw you up into a lorry, telling you something, and fire—shoot you—and then they’d say you were trying to escape.",
        "historical_note": "Ref: Summary shootings of suspects 'shot while trying to escape' during the 1920–1921 martial law period.",
        "submitted_by": "Community Contributor",
        "applied": True,
        "submitted_at": "2026-12-15 06:13",
        "original_text": "We had our own country, and we stood up and fought against it. And we were never too numerous, we were never too strong—because what is that saying? Any time they moved over, and you’re walking on the road, they’d pick you up, throw you up into a lorry, telling you something, and fire—shoot you—and then they’d say you were trying to escape."
    }
]

def load_transcript_suggestions() -> list:
    """Load user-submitted transcript corrections and suggestions."""
    if os.path.exists(TRANSCRIPT_SUGGESTIONS_FILE):
        try:
            with open(TRANSCRIPT_SUGGESTIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return list(DEFAULT_TRANSCRIPT_EDITS)
    return list(DEFAULT_TRANSCRIPT_EDITS)


def save_transcript_suggestion(
    timestamp_str: str,
    speaker_name: str,
    original_line: str,
    suggested_text: str,
    historical_note: str,
    submitted_by: str,
    apply_immediately: bool = True,
) -> None:
    """Persist user-suggested transcript fix and optionally apply it live to the transcript."""
    suggestions = load_transcript_suggestions()
    suggestions.insert(
        0,
        {
            "timestamp": timestamp_str.strip(),
            "speaker": speaker_name.strip() or "Pat Mannion",
            "original_text": original_line.strip(),
            "suggested_text": suggested_text.strip(),
            "historical_note": historical_note.strip(),
            "submitted_by": submitted_by.strip() or "Community Contributor",
            "applied": apply_immediately,
            "submitted_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        },
    )
    with open(TRANSCRIPT_SUGGESTIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(suggestions, f, indent=2, ensure_ascii=False)


def infer_slide_visual_summary(idx: int, total: int, filename: str) -> tuple[str, str, str]:
    """
    Provide contextual visual inference for extracted 1982 video slides based on
    chronological position in the family presentation.
    """
    if idx == 22:
        return (
            "Featured Archive Portrait",
            f"Slide #23 ({filename}) — Featured Archive Portrait & Homestead Keepsake",
            "General description: Featured archival photograph selected as the primary archive emblem, capturing the Mannion family heritage in Annaghmore West, Parish of Moylough, Co. Galway.",
        )
    pct = idx / max(1, total - 1)
    if pct < 0.22:
        return (
            "1916–1921 Era",
            f"Slide #{idx + 1} ({filename}) — East Galway & War of Independence Context",
            "General description: Early sequence photograph from the 1982 video presentation showing East Galway stone walls, Moylough/Mountbellew parish landmarks, or 1916–1921 historical context accompanying Pat Mannion's IRA account.",
        )
    elif pct < 0.45:
        return (
            "Folklore & Homestead",
            f"Slide #{idx + 1} ({filename}) — Annaghmore Homestead & Rural Galway Scenery",
            "General description: Mid-sequence photograph illustrating traditional County Galway stone cottages, turf/bogland (sliabh) holdings, and rural farmstead life around Annaghmore West and Moylough.",
        )
    elif pct < 0.80:
        return (
            "Family & Genealogy",
            f"Slide #{idx + 1} ({filename}) — Mannion Family Portrait & Ancestral Keepsake",
            "General description: Archival family portrait or keepsake photograph displayed during the Mannion genealogy and emigration account (Pittsburgh, Philadelphia, New York, England, and Annaghmore).",
        )
    else:
        return (
            "1982 Recording",
            f"Slide #{idx + 1} ({filename}) — New Year's Day 1982 Gathering in Annaghmore West",
            "General description: Late-sequence photograph from the January 1, 1982 family gathering in Annaghmore West featuring Pat Mannion (b. 1893, age 88), Paul Mannion, Gregory Mannion on Uilleann pipes, and relatives.",
        )


def make_irish_heritage_svg_card(title: str, category: str = "Archival Artifact") -> str:
    """
    Generate a crisp, high-resolution Irish heritage illustration card as a base64 SVG data URI
    so st.image() ALWAYS renders a rich visual without broken icons.
    """
    clean_title = (title or "Historical Artifact")[:68]
    clean_cat = (category or "Archive").upper()
    cat_lower = clean_cat.lower()
    if "medal" in cat_lower:
        emblem = "🎖️"
        subtitle = "Irish Revolutionary Service Medal (1916–1921)"
    elif "uniform" in cat_lower:
        emblem = "🧥"
        subtitle = "Period Military & Volunteer Uniform Reference"
    elif "weapon" in cat_lower:
        emblem = "⚔️"
        subtitle = "Period Firearm & Garrison Armament Reference"
    elif "eviction" in cat_lower:
        emblem = "🏚️"
        subtitle = "19th-Century County Galway Land & Eviction Archive"
    else:
        emblem = "☘️"
        subtitle = "County Galway Historical Location & Heritage Record"

    svg_str = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="520" viewBox="0 0 800 520">
      <defs>
        <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#0B2E22"/>
          <stop offset="55%" stop-color="#144533"/>
          <stop offset="100%" stop-color="#1E5B43"/>
        </linearGradient>
        <linearGradient id="goldBorder" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#C59B27"/>
          <stop offset="50%" stop-color="#E6C258"/>
          <stop offset="100%" stop-color="#C59B27"/>
        </linearGradient>
      </defs>
      <rect width="800" height="520" fill="url(#bg)" rx="16"/>
      <rect x="28" y="24" width="248" height="6" fill="#169B62" rx="3"/>
      <rect x="276" y="24" width="248" height="6" fill="#FFFFFF" rx="1"/>
      <rect x="524" y="24" width="248" height="6" fill="#FF883E" rx="3"/>
      <rect x="24" y="42" width="752" height="454" fill="none" stroke="url(#goldBorder)" stroke-width="2.5" rx="12"/>
      <rect x="34" y="52" width="732" height="434" fill="none" stroke="rgba(230,194,88,0.35)" stroke-width="1" rx="8"/>
      <rect x="310" y="78" width="180" height="30" fill="rgba(197,155,39,0.22)" stroke="#E6C258" stroke-width="1.2" rx="15"/>
      <text x="400" y="98" fill="#FDE68A" font-size="13" font-family="Georgia, serif" font-weight="bold" text-anchor="middle" letter-spacing="1.5">{clean_cat}</text>
      <text x="400" y="210" font-size="84" text-anchor="middle">{emblem}</text>
      <text x="400" y="285" fill="#FFFFFF" font-size="22" font-family="Georgia, serif" font-weight="bold" text-anchor="middle">{clean_title}</text>
      <text x="400" y="322" fill="#D8F3DC" font-size="16" font-family="sans-serif" text-anchor="middle">{subtitle}</text>
      <line x1="220" y1="355" x2="580" y2="355" stroke="rgba(230,194,88,0.45)" stroke-width="1.2"/>
      <text x="400" y="392" fill="#A7F3D0" font-size="14" font-family="sans-serif" text-anchor="middle">Annaghmore West, Moylough • East Galway Oral History Archive (1982)</text>
      <text x="400" y="422" fill="#CBD5E1" font-size="12.5" font-family="sans-serif" text-anchor="middle">Click 'Correct / Relabel Image' below to upload or link a local photograph</text>
    </svg>"""
    b64 = base64.b64encode(svg_str.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


COMMONS_SEARCH_FALLBACKS = {
    "1916_Medal.jpg": "1916 Medal Ireland Easter Rising",
    "Irish_War_of_Independence_Service_Medal.jpg": "War of Independence Medal Ireland",
    "Irish_Volunteers_in_Wexford,_1916.jpg": "Irish Volunteers 1916",
    "Michael_Collins_and_Arthur_Griffith.jpg": "Michael Collins Irish Volunteers",
    "Outside_the_London_and_North_Western_Hotel_in_Dublin,_April_21,_1921.jpg": "Black and Tans Dublin 1921",
    "Irish_Civil_War_National_Army_troops.jpg": "Irish Civil War National Army",
    "Side-by-side_double-barreled_shotgun.jpg": "double barrel shotgun",
    "Lee-Enfield_Rifle.jpg": "Lee-Enfield rifle",
    "Webley_Mk_VI_.455_Revolver.jpg": "Webley revolver",
    "Vickers_machine_gun_crew_1917.jpg": "Vickers machine gun",
    "Ahascragh_-_geograph.org.uk_-_1038641.jpg": "Ahascragh Galway",
    "Ahascragh_bridge_-_geograph.org.uk_-_1038629.jpg": "Ahascragh bridge",
    "Irish_eviction_scene,_c._1888_(22713809624).jpg": "battering ram eviction Ireland 1888",
    "Eviction_scene,_Ireland_(22713807784).jpg": "eviction cottage Ireland 1888",
    "Athenry_Castle_-_geograph.org.uk_-_2719684.jpg": "Athenry Castle Galway",
    "Ballygar_-_geograph.org.uk_-_1034688.jpg": "Ballygar Galway",
    "Moylough_castle_-_geograph.org.uk_-_957031.jpg": "Moylough Galway",
    "Mountbellew_-_geograph.org.uk_-_1413825.jpg": "Mountbellew Galway",
    "Tuam_Town_Hall_-_geograph.org.uk_-_2466353.jpg": "Tuam Galway",
}


def fetch_or_cache_wikimedia_image(
    commons_filename: str,
    fallback_svg_title: str = "Historical Artifact",
    custom_override: str = "",
    category: str = "Archive",
) -> str:
    """Resolve an image via custom override, ./ref_images/ cache, Wikimedia Commons API, or SVG card."""
    if custom_override:
        if os.path.exists(custom_override) and os.path.getsize(custom_override) > 512:
            return custom_override
        rel_candidate = os.path.join(BASE_DIR, custom_override)
        if os.path.exists(rel_candidate) and os.path.getsize(rel_candidate) > 512:
            return rel_candidate
        if custom_override.startswith(("http://", "https://", "data:")):
            return custom_override

    safe_name = commons_filename.replace(" ", "_")
    local_path = os.path.join(REF_IMG_DIR, safe_name)

    if os.path.exists(local_path) and os.path.getsize(local_path) > 4096:
        with open(local_path, "rb") as check_f:
            header_bytes = check_f.read(32)
        if not header_bytes.lstrip().startswith(b"<"):
            return local_path
        else:
            try:
                os.remove(local_path)
            except OSError:
                pass

    headers = {"User-Agent": "EastGalwayOralHistoryArchive/2.1 (Educational Archive; contact@archive.local)"}

    def _try_download(url: str) -> bool:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=7) as resp:
                ctype = resp.headers.get("Content-Type", "").lower()
                data = resp.read()
                if len(data) > 4096 and not data.lstrip().startswith(b"<") and ("image" in ctype or not ctype):
                    with open(local_path, "wb") as out:
                        out.write(data)
                    return True
        except Exception:
            pass
        return False

    for url in [
        f"https://commons.wikimedia.org/wiki/Special:FilePath/{urllib.request.quote(safe_name)}?width=800",
        f"https://commons.wikimedia.org/wiki/Special:FilePath/{urllib.request.quote(safe_name)}",
    ]:
        if _try_download(url):
            return local_path

    try:
        api_url = (
            "https://commons.wikimedia.org/w/api.php?action=query&format=json"
            f"&titles=File:{urllib.request.quote(safe_name)}&prop=imageinfo&iiprop=url&iiurlwidth=800"
        )
        req = urllib.request.Request(api_url, headers=headers)
        with urllib.request.urlopen(req, timeout=7) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            for page_data in payload.get("query", {}).get("pages", {}).values():
                ii = page_data.get("imageinfo", [])
                if ii:
                    thumb_url = ii[0].get("thumburl") or ii[0].get("url")
                    if thumb_url and _try_download(thumb_url):
                        return local_path
    except Exception:
        pass

    search_term = COMMONS_SEARCH_FALLBACKS.get(commons_filename) or COMMONS_SEARCH_FALLBACKS.get(safe_name)
    if search_term:
        try:
            search_url = (
                "https://commons.wikimedia.org/w/api.php?action=query&format=json"
                f"&generator=search&gsrsearch={urllib.request.quote(search_term)}&gsrnamespace=6&gsrlimit=3"
                "&prop=imageinfo&iiprop=url&iiurlwidth=800"
            )
            req = urllib.request.Request(search_url, headers=headers)
            with urllib.request.urlopen(req, timeout=7) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                for page_data in payload.get("query", {}).get("pages", {}).values():
                    ii = page_data.get("imageinfo", [])
                    if ii:
                        thumb_url = ii[0].get("thumburl") or ii[0].get("url")
                        if thumb_url and _try_download(thumb_url):
                            return local_path
        except Exception:
            pass

    return make_irish_heritage_svg_card(fallback_svg_title, category=category)


def load_comments() -> list:
    """Load saved feedback comments from JSON file."""
    if os.path.exists(COMMENTS_FILE):
        try:
            with open(COMMENTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return []
    return [
        {
            "name": "Archive Curator",
            "location": "Moylough / Galway",
            "timestamp": "1982-01-01 (Digitized 2026)",
            "comment": "Fáilte! Welcome to the Annaghmore Oral History Archive. Press Play on the live synced transcript or explore the East Galway map and family slides.",
        }
    ]


def save_comment(name: str, location: str, comment_text: str) -> None:
    """Append a new visitor comment to feedback_comments.json."""
    comments = load_comments()
    comments.insert(
        0,
        {
            "name": name.strip() or "Anonymous Visitor",
            "location": location.strip() or "Galway / Diaspora",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "comment": comment_text.strip(),
        },
    )
    with open(COMMENTS_FILE, "w", encoding="utf-8") as f:
        json.dump(comments, f, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# IRISH HERITAGE EDITORIAL THEME & MOBILE-RESPONSIVE CSS
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Lora:ital,wght@0,600;0,700;1,500&display=swap');

    .stApp {
        background-color: #FAF9F5;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        color: #1C2522;
    }
    .block-container {
        padding-top: 1.15rem;
        padding-bottom: 3rem;
        padding-left: 1.5rem;
        padding-right: 1.5rem;
        max-width: 1320px;
    }
    h1, h2, h3, h4 {
        font-family: 'Lora', Georgia, serif !important;
        color: #113829;
    }

    /* Sidebar Styling */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0D2B20 0%, #143D2E 100%);
        border-right: 2px solid #C59B27;
    }
    section[data-testid="stSidebar"] * {
        color: #F0FDF4 !important;
    }
    section[data-testid="stSidebar"] .stRadio label {
        background: rgba(255, 255, 255, 0.06);
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 8px;
        padding: 6px 10px;
        margin-bottom: 4px;
    }

    /* Irish Tricolour Top Accent Strip */
    .tricolour-bar {
        height: 6px;
        width: 100%;
        border-radius: 6px;
        background: linear-gradient(90deg, #169B62 0%, #169B62 33.3%, #FFFFFF 33.3%, #FFFFFF 66.6%, #FF883E 66.6%, #FF883E 100%);
        margin-bottom: 0.85rem;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
    }

    /* Hero Banner with Featured Slide #23 Thumbnail & Rotating Emblem */
    .hero-banner {
        background: linear-gradient(135deg, #0B2E22 0%, #154734 55%, #1E6047 100%);
        border: 1.5px solid #C59B27;
        color: #FFFFFF;
        padding: 1.45rem 1.75rem;
        border-radius: 16px;
        box-shadow: 0 12px 28px rgba(11, 46, 34, 0.18);
        margin-bottom: 1.15rem;
        display: flex;
        align-items: center;
        gap: 1.25rem;
    }
    .hero-thumb-box {
        width: 96px;
        height: 96px;
        min-width: 96px;
        border: 2.5px solid #E6C258;
        border-radius: 16px;
        overflow: hidden;
        background: rgba(197, 155, 39, 0.18);
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .hero-thumb-box img {
        width: 100%;
        height: 100%;
        object-fit: cover;
    }
    .icon-carousel-track {
        display: flex;
        flex-direction: column;
        animation: rotateIcons 12s infinite cubic-bezier(0.65, 0, 0.35, 1);
    }
    .icon-carousel-item {
        height: 96px;
        width: 96px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 2.6rem;
    }
    @keyframes rotateIcons {
        0%, 16%   { transform: translateY(0px); }
        20%, 36%  { transform: translateY(-96px); }
        40%, 56%  { transform: translateY(-192px); }
        60%, 76%  { transform: translateY(-288px); }
        80%, 96%  { transform: translateY(-384px); }
        100%      { transform: translateY(0px); }
    }
    .hero-title {
        font-family: 'Lora', Georgia, serif;
        font-size: 1.9rem;
        font-weight: 700;
        letter-spacing: -0.01em;
        margin: 0 0 0.25rem 0;
        color: #FFFFFF;
    }
    .hero-subtitle {
        font-size: 0.96rem;
        color: #E2F5EA;
        margin: 0 0 0.7rem 0;
        line-height: 1.45;
    }
    .hero-pills {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
    }
    .hero-pill {
        background: rgba(255, 255, 255, 0.13);
        border: 1px solid rgba(230, 194, 88, 0.45);
        color: #FEF9C3;
        padding: 3px 11px;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
    }

    /* Quick-Start Guide & Context Cards */
    .welcome-strip {
        background: #FFFFFF;
        border: 1px solid #D6D3C9;
        border-left: 5px solid #169B62;
        border-radius: 10px;
        padding: 0.85rem 1.15rem;
        margin-bottom: 1rem;
        font-size: 0.9rem;
        color: #293530;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.03);
    }
    .context-banner {
        background: #FFFDF5;
        border: 1px solid #F3E3B2;
        border-left: 5px solid #C59B27;
        border-radius: 10px;
        padding: 0.9rem 1.15rem;
        margin-bottom: 1rem;
        font-size: 0.9rem;
        color: #292524;
        line-height: 1.5;
    }
    .archive-dossier-box {
        background-color: #F4F8F6;
        border: 1px solid #CBD5E1;
        border-left: 4px solid #154734;
        padding: 0.95rem 1.15rem;
        border-radius: 8px;
        margin-bottom: 0.75rem;
    }
    .timeline-detail-card {
        background: linear-gradient(180deg, #F2F9F5 0%, #FFFFFF 100%);
        border: 1px solid #B7E4C7;
        border-left: 5px solid #169B62;
        padding: 1.15rem 1.35rem;
        border-radius: 12px;
        margin-bottom: 1rem;
    }
    .dialect-box {
        background-color: #FFFDF5;
        border: 1px solid #F3E3B2;
        border-left: 4px solid #C59B27;
        padding: 0.95rem 1.15rem;
        border-radius: 10px;
        margin-bottom: 0.75rem;
    }
    .image-label-bar {
        background-color: #F4F3EE;
        border: 1px solid #DCD9CE;
        border-top: none;
        border-radius: 0 0 10px 10px;
        padding: 0.6rem 0.8rem;
        font-size: 0.85rem;
        color: #1C2522;
        margin-bottom: 0.75rem;
    }
    .visual-inference-note {
        display: block;
        margin-top: 5px;
        font-size: 0.8rem;
        color: #475569;
        font-style: italic;
        line-height: 1.4;
    }
    .artifact-badge {
        display: inline-block;
        background-color: #154734;
        color: #FEF9C3;
        border: 1px solid #C59B27;
        font-size: 0.72rem;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 4px;
        margin-right: 6px;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .comment-card {
        background-color: #FFFFFF;
        border: 1px solid #DCD9CE;
        border-left: 4px solid #169B62;
        border-radius: 10px;
        padding: 0.9rem 1.1rem;
        margin-bottom: 0.75rem;
    }
    .timestamp-badge {
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 0.82rem;
        background-color: #ECFDF5;
        color: #065F46;
        border: 1px solid #A7F3D0;
        padding: 2px 8px;
        border-radius: 6px;
        margin-right: 6px;
    }
    .ref-code-badge {
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 0.8rem;
        background-color: #FEF9C3;
        color: #854D0E;
        border: 1px solid #FDE047;
        padding: 2px 7px;
        border-radius: 5px;
        margin-right: 6px;
    }
    .link-grid {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
        margin-top: 0.45rem;
    }
    .ext-link-btn {
        display: inline-block;
        background-color: #F8F7F2;
        border: 1px solid #C59B27;
        color: #113829 !important;
        text-decoration: none !important;
        padding: 0.38rem 0.75rem;
        border-radius: 8px;
        font-size: 0.83rem;
        font-weight: 600;
        transition: all 0.15s ease;
    }
    .ext-link-btn:hover {
        background-color: #154734;
        border-color: #154734;
        color: #FFFFFF !important;
    }

    /* Scrollable Mobile-Friendly Tabs */
    div[data-baseweb="tab-list"] {
        overflow-x: auto;
        flex-wrap: nowrap !important;
        scrollbar-width: thin;
        padding-bottom: 4px;
    }
    button[data-baseweb="tab"] {
        font-family: 'Lora', Georgia, serif !important;
        font-weight: 700 !important;
        font-size: 0.94rem !important;
        white-space: nowrap !important;
    }

    /* Mobile Responsive Breakpoints (Phones & Tablets <= 768px) */
    @media (max-width: 768px) {
        .block-container {
            padding-top: 0.75rem !important;
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
        }
        .hero-banner {
            flex-direction: column;
            align-items: flex-start;
            padding: 1.1rem 1.15rem;
            gap: 0.85rem;
        }
        .hero-thumb-box {
            width: 76px;
            height: 76px;
            min-width: 76px;
        }
        .hero-title {
            font-size: 1.38rem !important;
            line-height: 1.25;
        }
        .hero-subtitle {
            font-size: 0.88rem !important;
        }
        .hero-pill {
            font-size: 0.74rem;
            padding: 2px 8px;
        }
        .welcome-strip, .context-banner, .timeline-detail-card {
            padding: 0.8rem 0.95rem;
            font-size: 0.86rem;
        }
        .ext-link-btn {
            font-size: 0.78rem;
            padding: 0.34rem 0.62rem;
        }
        /* Larger touch targets on mobile */
        .stButton > button {
            min-height: 42px;
            font-size: 0.88rem;
        }
    }


/* =========================================================================
   MOBILE-NATIVE LAYOUT, TABS, INPUTS & HIGH-CONTRAST COLOR FIXES
   ========================================================================= */
button[data-baseweb="tab"], button[data-baseweb="tab"] * {
    color: #113829 !important;
    background-color: #F4F3EE !important;
    opacity: 1 !important;
}
button[data-baseweb="tab"][aria-selected="true"],
button[data-baseweb="tab"][aria-selected="true"] * {
    color: #FFFFFF !important;
    background-color: #0B2E22 !important;
    opacity: 1 !important;
}
div[data-baseweb="tab-list"] {
    background-color: transparent !important;
    gap: 8px !important;
    padding: 6px 2px 10px 2px !important;
    overflow-x: auto !important;
    -webkit-overflow-scrolling: touch !important;
}

/* Fix Input Fields, Textareas & Select Dropdowns on Mobile/Dark Themes */
[data-baseweb="input"],
[data-baseweb="input"] > div,
[data-baseweb="base-input"],
div[data-baseweb="select"] > div,
textarea,
input[type="text"],
input[type="search"] {
    background-color: #FFFFFF !important;
    color: #1C2522 !important;
    -webkit-text-fill-color: #1C2522 !important;
    border-color: #C59B27 !important;
    opacity: 1 !important;
}
[data-baseweb="input"] input,
[data-baseweb="base-input"] input,
[data-baseweb="select"] span,
[data-baseweb="select"] div {
    color: #1C2522 !important;
    -webkit-text-fill-color: #1C2522 !important;
    opacity: 1 !important;
}

/* Fix Button Text & Icon Legibility */
.stButton > button {
    background-color: #FFFFFF !important;
    color: #113829 !important;
    border: 1.5px solid #C59B27 !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}
.stButton > button *,
.stButton > button p,
.stButton > button span,
.stButton > button div {
    color: #113829 !important;
    -webkit-text-fill-color: #113829 !important;
    opacity: 1 !important;
}
.stButton > button:hover,
.stButton > button:active {
    background-color: #0B2E22 !important;
    color: #FFFFFF !important;
    border-color: #0B2E22 !important;
}
.stButton > button:hover *,
.stButton > button:active * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

/* Expanders & Cards */
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary * {
    color: #113829 !important;
    background-color: #FFFFFF !important;
    opacity: 1 !important;
}

@media (max-width: 768px) {
    .stApp,
    .stApp [data-testid="stAppViewContainer"],
    .stApp [data-testid="stMain"],
    [data-testid="stHeader"] {
        background-color: #FAF9F5 !important;
        color: #1C2522 !important;
    }
    .block-container {
        padding-top: 0.65rem !important;
        padding-left: 0.75rem !important;
        padding-right: 0.75rem !important;
        padding-bottom: 4.5rem !important;
    }
    .hero-banner {
        flex-direction: row !important;
        align-items: center !important;
        padding: 0.95rem 1rem !important;
        gap: 0.85rem !important;
        border-radius: 14px !important;
    }
    .hero-thumb-box {
        width: 68px !important;
        height: 68px !important;
        min-width: 68px !important;
        border-radius: 12px !important;
    }
    .icon-carousel-item {
        height: 68px !important;
        width: 68px !important;
        font-size: 2rem !important;
    }
    @keyframes rotateIcons {
        0%, 16%   { transform: translateY(0px); }
        20%, 36%  { transform: translateY(-68px); }
        40%, 56%  { transform: translateY(-136px); }
        60%, 76%  { transform: translateY(-204px); }
        80%, 96%  { transform: translateY(-272px); }
        100%      { transform: translateY(0px); }
    }
    .hero-title {
        font-size: 1.25rem !important;
        line-height: 1.22 !important;
        color: #FFFFFF !important;
    }
    .hero-subtitle {
        font-size: 0.84rem !important;
        line-height: 1.38 !important;
        color: #E2F5EA !important;
        margin-bottom: 0.45rem !important;
    }
    .hero-banner, .hero-banner strong, .hero-banner span, .hero-banner div {
        color: #FFFFFF !important;
    }
    .hero-pill {
        color: #FEF9C3 !important;
        background: rgba(11, 46, 34, 0.72) !important;
        font-size: 0.72rem !important;
        padding: 2px 8px !important;
    }
    .welcome-strip,
    .context-banner,
    .timeline-detail-card,
    .comment-card,
    .dialect-box,
    .archive-dossier-box {
        background-color: #FFFFFF !important;
        color: #1C2522 !important;
        border-color: #D6D3C9 !important;
        border-radius: 12px !important;
        padding: 0.85rem 0.95rem !important;
    }
    .context-banner, .dialect-box {
        background-color: #FFFDF5 !important;
    }
    .timeline-detail-card {
        background: #F2F9F5 !important;
    }
    .context-banner *, .welcome-strip *, .timeline-detail-card *, .comment-card *, .dialect-box *, .archive-dossier-box * {
        color: #1C2522 !important;
    }
    .context-banner strong, .welcome-strip strong, .timeline-detail-card strong, .comment-card strong, .dialect-box strong {
        color: #113829 !important;
    }
    .stMarkdown, .stMarkdown p, .stMarkdown li, label {
        color: #1C2522 !important;
        font-size: 0.95rem !important;
    }
    .ext-link-btn {
        background-color: #F8F7F2 !important;
        color: #113829 !important;
        -webkit-text-fill-color: #113829 !important;
        border: 1px solid #C59B27 !important;
        min-height: 36px;
        display: inline-flex;
        align-items: center;
    }
    [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        gap: 0.5rem !important;
    }
    [data-testid="stHorizontalBlock"] > div {
        width: 100% !important;
        min-width: 100% !important;
        flex: 1 1 100% !important;
    }
    .stButton > button {
        min-height: 44px !important;
        border-radius: 10px !important;
        font-size: 0.92rem !important;
    }
}

    </style>
    """,
    unsafe_allow_html=True,
)

try:
    from modern_theme import apply_modern_theme
    apply_modern_theme()
except Exception:
    pass

try:
    from historical_context import render_context as render_keyword_context
except Exception:
    render_keyword_context = None

try:
    from family_tree import render_family_tree
except Exception:
    render_family_tree = None


# ---------------------------------------------------------------------------
# DATA: IRISH MILITARY ARCHIVES (MILITARYARCHIVES.IE) PRIMARY SOURCES
# ---------------------------------------------------------------------------
MILITARY_ARCHIVES_RECORDS = [
    {
        "ref_code": "1916 Local Agitation",
        "title": "The Moylough Cattle Drive of 1916 (Easter Week Context)",
        "locations": "Moylough, Mullaghmore, Kilkerrin, Co. Galway",
        "people": "Local Moylough & Kilkerrin Smallholders / Tenant Agitation",
        "url": "https://www.galwaydecadeofcommemoration.org/content/places/the-moylough-cattle-drive-of-1916",
        "summary": "Local commemorative record documenting Easter 1916 cattle-driving and land-division agitation in the Moylough area.",
        "details": (
            "Provides local East Galway context around Moylough and neighboring Kilkerrin (home parish of Pat Mannion's "
            "mother, Margaret Higgins of Coolkeen) during Easter Week 1916, alongside Volunteer mobilization."
        ),
    },
    {
        "ref_code": "MSPC Operation Record",
        "title": "Activity in Moylough, County Galway (1916–1923)",
        "locations": "Moylough, Annaghmore, Ballygar Road (N63)",
        "people": "Local Moylough & Mountbellew IRA Volunteers",
        "url": "https://www.militaryarchives.ie/en/online-collections/military-service-pensions-collection-1916-1923/brigade-activity-reports/operations/activity-in-moylough-galway",
        "summary": "Official Brigade Activity Report operation record logging IRA actions, road trenching, and ambush activity in Moylough, Co. Galway.",
        "details": (
            "Corroborates Pat Mannion's account of the ambush near Moylough graveyard on the main road from Ballygar "
            "and local scouting operations around Moylough parish during the War of Independence."
        ),
    },
    {
        "ref_code": "MA/MSPC/RO/265",
        "title": "Mountbellew & Moylough Company Roll — 1st Battalion, 3rd (South Roscommon) Brigade",
        "locations": "Mountbellew, Moylough, Menlough, Caltra, Ballymacward, Gurteen",
        "people": "Capt. John Clancy (Moylough), 1st Lt. Michael Bannerton (Mountbellew), 2nd Lt. Michael Doyle, Bn. O/C James Haverty (Springlawn), Thomas Higgins (deceased), Vice O/C Patrick Ruane (Caltra Green), Adj. Patrick Kilcommons, QM Michael Kelly (Vermount)",
        "url": "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Membership/8/RO%2060%20-%20611/MA-MSPC-RO-265.pdf",
        "summary": "Official IRA Company and 1st Battalion (Mountbellew) Membership Roll as of 11 July 1921 (Truce) and 1 July 1922.",
        "details": (
            "Documents the exact command structure of the Mountbellew Company (18 active members under Captain John Clancy of Moylough) "
            "and the wider 1st (Mountbellew) Battalion (64 all ranks across Mountbellew, Menlough, Caltra, Ballymacward, and Gurteen). "
            "Notably lists Thomas Higgins as an early Battalion O/C—directly matching the Moylough/Kilkerrin Higgins family referenced by Pat Mannion."
        ),
    },
    {
        "ref_code": "Brigade Activity Report",
        "title": "3rd (South Roscommon) Brigade, 2nd Western Division — Organizational Report",
        "locations": "Mountbellew, Ballygar, Ahascragh, Newbridge, Menlough, Ballymacward",
        "people": "1st (Mountbellew) Battalion & 2nd (Ballygar) Battalion Command Staff",
        "url": "https://www.militaryarchives.ie/en/online-collections/military-service-pensions-collection-1916-1923/brigade-activity-reports/brigades/3-south-roscommon-brigade-2-western-division",
        "summary": "Divisional Brigade Activity Report detailing how East Galway border parishes were organized into the 1st (Mountbellew) and 2nd (Ballygar) Battalions.",
        "details": (
            "Explains why Pat Mannion describes North-East Galway units gathering at both Ballygar (convention site) and "
            "Mountbellew (barracks attacks): Mountbellew (1st Bn, 64 men) and Ballygar/Ahascragh/Newbridge (2nd Bn, 132 men) "
            "operated side-by-side under the 2nd Western Division."
        ),
    },
    {
        "ref_code": "MA/MSPC/RO/267",
        "title": "2nd (Ballygar) Battalion Membership Roll (Ballygar, Ahascragh & Newbridge)",
        "locations": "Ballygar, Ahascragh, Newbridge, Ballinamore, Fohena, Killure",
        "people": "2nd Battalion Officers & Volunteers (132 All Ranks)",
        "url": "http://mspcsearch.militaryarchives.ie/docs/files/PDF_Membership/8/MA-MSPC-RO-267.pdf",
        "summary": "Official IRA Membership Roll covering Ballygar, Ahascragh, and Newbridge companies.",
        "details": (
            "Covers the exact East Galway parishes referenced throughout Pat Mannion's oral history—including Ballygar "
            "(where the brigade convention in green uniforms took place), Ahascragh (the Mannion family burial parish), "
            "and Newbridge (where cousin Bridget Mannion married Tully)."
        ),
    },
    {
        "ref_code": "MA/MSPC/RO/273",
        "title": "4th (Tuam) Brigade, North Galway — Correspondence & Garrison Operations",
        "locations": "Tuam, Mountbellew, Mount Talbot",
        "people": "Thomas Dunleavy (1st Bn / Column O/C), Tuam Brigade Old IRA Committee",
        "url": "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Membership/8/RO%2060%20-%20611/MA-MSPC-RO-273.pdf",
        "summary": "Tuam Brigade records documenting operations against Free State garrisons at Mountbellew and Mount Talbot during the Civil War.",
        "details": (
            "Corroborates Pat Mannion's account of the post-Treaty split and Civil War operations targeting the "
            "garrison at Mountbellew after the barracks was handed over to Free State forces in 1922."
        ),
    },
    {
        "ref_code": "MSPC File DP4409",
        "title": "Thomas Higgins — Marless, Summerville, Moylough, Co. Galway",
        "locations": "Marless, Summerville, Moylough, Co. Galway",
        "people": "Thomas Higgins (Mountbellew Battalion O/C / Moylough Higgins Family)",
        "url": "https://www.militaryarchives.ie/uploads/documents/R20-release-names.pdf",
        "summary": "Military Service Pensions Collection dependent/service record for Thomas Higgins of Summerville, Moylough.",
        "details": (
            "Links the Moylough/Kilkerrin Higgins family (Pat Mannion's mother was Margaret Higgins of Coolkeen, Kilkerrin) "
            "directly to the leadership of the 1st (Mountbellew) Battalion IRA."
        ),
    },
    {
        "ref_code": "MSPC File WMSP34REF2780",
        "title": "Laurence Lardner — Galway Brigade & Mountbellew Area Operations",
        "locations": "Mountbellew, Athenry, Castledaly, Co. Galway",
        "people": "Laurence Lardner & Galway Brigade Volunteers",
        "url": "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Pensions/R1/MSP34REF2780LaurenceLardner/WMSP34REF2780LaurenceLardner.pdf",
        "summary": "Pension application file detailing 1916–1921 IRA mobilization and barracks attacks across Athenry and Mountbellew.",
        "details": (
            "Provides first-hand corroboration of Volunteer marches between Athenry and Mountbellew and the chronic "
            "shortage of rifles and explosives that forced Volunteers to rely on shotguns and ruses."
        ),
    },
    {
        "ref_code": "RIC Claimants Register",
        "title": "Index to RIC Compensation Claimants (Mountbellew & Ballygar Garrisons)",
        "locations": "Mountbellew RIC Barracks, Ballygar RIC Barracks",
        "people": "2nd District Inspector & RIC Constables stationed at Mountbellew",
        "url": "https://www.militaryarchives.ie/fileadmin/user_upload/Documents_2/2020/Index_to_RIC_claimants_word_checked.pdf",
        "summary": "Register of Royal Irish Constabulary officers who filed compensation/disbandment claims after evacuating Mountbellew and Ballygar.",
        "details": (
            "Confirms the strong RIC and Black and Tan garrison at Mountbellew Barracks and its eventual evacuation "
            "following the Anglo-Irish Treaty, matching Pat Mannion's narrative in Part 1."
        ),
    },
]

# ---------------------------------------------------------------------------
# DATA: COMPLETE TRANSCRIPT (RECONCILED WITH YOUTUBE & ALPHABET RHYME)
# ---------------------------------------------------------------------------
TRANSCRIPT_SECTIONS = {
    "Part 1: Opening Preamble, 1916 Rising & Mountbellew RIC Barracks Raids": {
        "era": "1916–1921 | [00:00:11 – 00:09:12]",
        "summary": (
            "Begins with a brief family preamble on the tape before Pat Mannion recounts North-East Galway IRA "
            "operations around Athenry, Moylough, Ballygar, and Mountbellew—including the Easter 1916 night march "
            "from Athenry, the Ballygar Brigade convention, capturing 14 off-duty RIC/Black and Tans outside Hughes's "
            "pub, and two night raids on Mountbellew RIC Barracks."
        ),
        "dialogue": [
            ("00:00:11", "Family (Preamble)", "You look it up on your signs. Show you the way to go. Show you where to go—many miles. Signs—S-I-G-N. Let's look it up under what it says in the question. Whatever it says in the question.", "Tape preamble recorded prior to Pat Mannion's interview."),
            ("00:00:47", "Pat Mannion", "We had our own country, and we stood up and fought against it. And we were never united, and never since—because what is that saying? And the Tans came over, and you’re walking on the road, they’d pick you up, throw you up into a lorry, telling you something, and fire—shoot you—and then they’d say you were trying to escape.", "Ref: Summary shootings of suspects 'shot while trying to escape' during the 1920–1921 martial law period."),
            ("00:01:28", "Interviewer", "Are they from here?", ""),
            ("00:01:30", "Pat Mannion", "1922 then came along. We walked from here to Mountbellew, and we pulled up at Frankie Brogan’s house at the bridge, and met all our companions. And that house was occupied over by Joey Egan. We went down the back, crossed walls and through gardens. The night was dark, just pitch—you wouldn't see a hand before you, within a yard of you.", "Ref: Mobilization toward Mountbellew via Frankie Brogan's house at the bridge and Joey Egan's house (cf. MSP34REF2780)."),
            ("00:02:05", "Pat Mannion", "We got inside a forward wall, and of course, the back of the barracks... [overlapping radio/tape bleed: *I hate this* 'Choo-Choo Ch'Boogie'] ...six foot, maybe seven, and we all went in a few rooms a few guns, that's all we had, a few shotguns.", ""),
            ("00:02:43", "Interviewer", "Into the barracks, is it?", ""),
            ("00:02:44", "Pat Mannion", "The barracks in Mountbellew. And the O/C [Officer Commanding] withdrew. He said, 'We’ll lose all our men if we open fire at the back of the barracks.'", ""),
            ("00:02:59", "Interviewer", "You’d lose all your men, or they would?", ""),
            ("00:03:01", "Pat Mannion", "'We'd lose all our men.' Our O/C told us that. We had no way to escape—we couldn't get back and get out of that place, out in the open, and they had the range of that wall from all the windows in the top of the barracks. And if they put the machine gun on that, we’d be all killed. So it was called off that night.", "Ref: Reconnaissance of Mountbellew RIC Barracks (1st Mountbellew Bn., MA/MSPC/RO/265); attack aborted due to lack of cover and heavy RIC upper-floor firepower."),
            ("00:03:29", "Pat Mannion", "Then we had a convention in Ballygar—the whole of North-East Galway—and they were in uniform, some of them. There was something new to some of us, to see the uniform with leggings.", "Ref: Brigade convention in Ballygar (2nd Ballygar Battalion HQ, MA/MSPC/RO/267, 132 all ranks) to organize companies and procure arms."),
            ("00:03:44", "Interviewer", "Green, is it?", ""),
            ("00:03:45", "Pat Mannion", "Mhm. And every man in his own part of the country as it was, to get arms, to fight, and continue the fight.", ""),
            ("00:03:58", "Interviewer", "And did you vote for the Treaty?", ""),
            ("00:04:01", "Pat Mannion", "Every man in it voted for the treaty as it stood, on condition they’d get arms to fight. Well, after a month or maybe two, the whole brigade gathered at Mountbellew, and there wasn't room for them in the streets. And Mountbellew barracks had a strong garrison at that time—the RIC, the Black and Tans—they were very strong, too strong for us.", "Ref: Mountbellew RIC Barracks garrison (see RIC Compensation Claimants Register for Mountbellew 2nd District Inspector & constables)."),
            ("00:04:33", "Pat Mannion", "However, they were coming out to Hughes's [pub] to have a drink, and we were arresting them and we put them in two garages. Two more would come out in maybe ten minutes' time, and we’d arrest them and put them in. And the men in the barracks thought they were having a great night outside! Two more came, and two more in, and finally we had about fourteen in the garage. And the station had gotten very weak at that time.", "Ref: Mountbellew town disarmament/arrest operation targeting RIC and Black and Tans outside Hughes's pub."),
            ("00:05:17", "Pat Mannion", "And I don't know what happened, that they never attacked the barracks—the headmen didn't. They didn't fire a shot or approach the barracks; they went. I don't know what happened.", ""),
            ("00:05:34", "Interviewer", "Was it the Black and Tans that were in the barracks?", ""),
            ("00:05:36", "Pat Mannion", "Yes.", ""),
            ("00:05:37", "Interviewer", "And when did they go?", ""),
            ("00:05:46", "Pat Mannion", "After the Treaty. That went on for two or three weeks. And Frankie Brogan came over here to my village, and the four of us, and brought us in. We came off at the bridge and met five more fellows; there was only nine of us in it. I got a double-barreled shotgun from one of the headmen, and I got one cartridge. I gave him the gun back—that's all you have to give me, keep your gun.", "Ref: Evacuation of Crown forces from Mountbellew in early 1922 following the Anglo-Irish Treaty."),
            ("00:06:21", "Pat Mannion", "So he gave me two [cartridges]. We took off down the street and up to the barracks door. Knocked. It was from Frankie Brogan we heard there was a Constable Kelly in the pub, on the gadh [on the spree/drinking]. And the gadh let him go, and he slipped off and got into the barracks. And he was in bed when we knocked at the door.", "Ref: Night attack on Mountbellew RIC Barracks using Constable Kelly's name as a ruse to gain entry."),
            ("00:06:56", "Pat Mannion", "The O/C knocked at the door: 'Who's there?' — 'Constable Kelly.' — 'Constable Kelly, Constable Kelly... is Constable Kelly in?' — 'Yes, he's in bed,' says the other man.", ""),
            ("00:07:08", "Pat Mannion", "You see what happened? Next thing, I heard rattling in the day room. The window wasn't far from the barracks door. So I stepped back, and the bolts were drawn—they were loading inside. And I signaled the O/C and called him over, and I told him they were loading inside. 'They have rifles,' I said, 'they're putting the magazines in there—get in the rear, stay here.' They got upstairs anyway. They went upstairs and you couldn't count them—they kept firing for a half an hour.", ""),
            ("00:07:53", "Interviewer", "Machine guns out the windows. Um, did they kill any of you?", ""),
            ("00:07:56", "Pat Mannion", "We retreated down to Brannelly’s shop in the car. And what saved us was the footpath outside Brannelly’s shop. And if they had the courage while they were pushing the machine gun around to rake the street, they’d have gotten the bunch of us there at Brannelly’s front door.", "Ref: Brannelly's shop on the main street in Mountbellew, where the raised stone kerb/footpath shielded the Volunteers from grazing machine-gun fire."),
            ("00:08:17", "Interviewer", "And was any of you killed at the barracks? You got away before the Tans opened fire on you?", ""),
            ("00:08:24", "Pat Mannion", "Well, they were firing all the time. And why not? That was the barracks they were guarding.", ""),
            ("00:08:35", "Pat Mannion", "Was there another? We did a second one and tried to take it over one night. And one man went somewhere for petrol—there was no petrol in Moylough—and he came back with none. We wanted the petrol to set fire to the shed at the back of the barracks, where there wouldn't be water, so they'd come out and we'd see them. And the men were going to be in the wall, and we were to break out the front door, rush in, and get the arms. That's what we wanted. And we failed in that too.", "Ref: Second IRA night raid on Mountbellew Barracks (see Mountbellew Co. Roll MA/MSPC/RO/265, Capt. John Clancy of Moylough)."),
        ],
    },
    "Part 2: Anglo-Irish Treaty, Boundary Commission, Moylough Ambush & Civil War": {
        "era": "1920–1925 | [00:09:16 – 00:19:55]",
        "summary": (
            "Pat discusses the Treaty split, Éamon de Valera and Arthur Griffith, Michael Collins's "
            "ambush at Béal na Bláth, the Dáil/Sinn Féin courts, the 1925 Boundary Commission, the Moylough "
            "graveyard ambush (where Volunteers had no proper rifles), the burning of Tuam, and the Civil War "
            "executions of the 77 Republicans."
        ),
        "dialogue": [
            ("00:09:16", "Interviewer", "And was there another group, you know—was there a pro- and anti-Treaty group? You know, the ones that were against the Treaty, were they trying to take over as well?", ""),
            ("00:09:26", "Pat Mannion", "It was a long time before... I don't know how long. The Free State lads took over the barracks.", "Ref: Handover of Mountbellew Barracks to the Provisional/Free State National Army in 1922 and subsequent anti-Treaty operations against Mountbellew garrison (MA/MSPC/RO/273)."),
            ("00:09:36", "Interviewer", "Ye? And weren't you for the Treaty?", ""),
            ("00:09:37", "Pat Mannion", "No. Well, I was on the condition they'd get arms to continue the fight. We had no arms, so there was no use to the ones we had.", ""),
            ("00:09:49", "Interviewer", "You know when you were trying to get over Mountbellew barracks, was there another group as well—the anti-Treatyites?", ""),
            ("00:09:56", "Pat Mannion", "No, we were all one at that time.", ""),
            ("00:09:58", "Interviewer", "Oh, you didn't split yet?", ""),
            ("00:10:00", "Pat Mannion", "We didn't split at that time. It was after that time they split up and accepted the Treaty. And I don't know who gave the orders to raid the barracks for arms—I don't know was it Collins, Michael Collins, or...", ""),
            ("00:10:12", "Interviewer", "Were you on the Republican side, or do you know? And whose side were you on?", ""),
            ("00:10:17", "Pat Mannion", "The Republican side.", ""),
            ("00:10:18", "Interviewer", "Were you with Collins, you are?", ""),
            ("00:10:20", "Pat Mannion", "No, de Valera's side.", ""),
            ("00:10:25", "Interviewer", "And what was Collins like that time, can you remember?", ""),
            ("00:10:30", "Pat Mannion", "Collins—he got shot in Cork, wasn't he? At Béal na Bláth. Some say it was an ambush by our fellows.", "Ref: Death of Michael Collins at Béal na Bláth, Co. Cork, August 22, 1922."),
            ("00:10:38", "Interviewer", "Who do you think shot him?", ""),
            ("00:10:40", "Pat Mannion", "I don't know, it's a mystery to me. I haven't the right foundation of how it happened. Some say he was in an ambush—the same old position.", ""),
            ("00:10:51", "Interviewer", "And do you remember the time Dev went back to the... he didn't go back, I mean. Did you know about that—that he didn't go back, like?", ""),
            ("00:11:03", "Pat Mannion", "Yeah, taking the Treaty... we did.", ""),
            ("00:11:04", "Interviewer", "And why did you think he didn't go back?", ""),
            ("00:11:08", "Pat Mannion", "He wanted Griffith to go back—Arthur Griffith. He left it at home, and they went back to sign the Treaty. And they weren't supposed to sign it until they'd ring Dublin.", "Ref: The December 3–6, 1921 London Treaty negotiations; Cabinet instructions to consult Dublin before signing, and Lloyd George's ultimatum of 'immediate and terrible war.'"),
            ("00:11:23", "Interviewer", "And why didn't they ring? They all were sent by Dev—why didn't they ring?", ""),
            ("00:11:27", "Pat Mannion", "From London, well they had a meeting—they were supposed to ring back here what they were getting, and they didn't do it. And my God, they sent through the paper across the space, 'Sign that,' he says, 'or I'll loose the dogs of war in your country.' The Treaty was forced upon them and put down their throats.", ""),
            ("00:11:51", "Interviewer", "Yeah, well our teacher told us at school now that maybe de Valera didn't go back because he knew they'd have to accept the Treaty, and if he had accepted the Treaty, the people would go against him. You know, if it was him that signed the Treaty.", ""),
            ("00:12:04", "Pat Mannion", "Oh, I don't suppose he would preach to Griffith—no, no one. If he had gone back, he was supposed to stay at home and get a reply from them what they were getting. Say nothing here, and then whether de Valera accepted it or not, we don't know.", ""),
            ("00:12:30", "Interviewer", "Were there phones at that time?", ""),
            ("00:12:31", "Pat Mannion", "Well, wouldn't there be?", ""),
            ("00:12:32", "Interviewer", "And did they use them? Our teacher told us they didn't use the phones because they'd be tapped, is it?", ""),
            ("00:12:38", "Pat Mannion", "I couldn't tell you anything about that—I'm not sure about the phones, but I think they were supposed to ring, and they didn't do it. They signed. What's the good of talking?", ""),
            ("00:12:52", "Interviewer", "Do you remember the Boundary Commission then?", ""),
            ("00:12:55", "Pat Mannion", "The Boundary? The Boundary was put on below there—the Ballymacward [or border] wall, as they call it.", "Ref: Article 12 of the Anglo-Irish Treaty and the 1924–1925 Irish Boundary Commission."),
            ("00:13:05", "Interviewer", "She [ordinary people] didn't hear anything about it until later. It wasn't publicized until later, sure it wasn't?", ""),
            ("00:13:11", "Pat Mannion", "Oh, it was there since the Treaty was signed.", ""),
            ("00:13:14", "Interviewer", "But she didn't know—the ordinary people didn't know about it?", ""),
            ("00:13:18", "Pat Mannion", "Ordinary people? Yeah. Why wouldn't they?", ""),
            ("00:13:23", "Interviewer", "In 1925?", ""),
            ("00:13:25", "Pat Mannion", "I don't know what year.", ""),
            ("00:13:27", "Interviewer", "Wasn't it later? You know, they had it done for a good while before they put it in the papers and that.", ""),
            ("00:13:33", "Pat Mannion", "I couldn't say. And the Sinn Féin courts, they opened. Someone would be summoned for this and that, and they wouldn't recognize the Sinn Féin court—they went to the British courts, and the RIC protected them.", "Ref: The Dáil / Sinn Féin Courts established by the First Dáil in 1919–1920 as an alternative republican judiciary in County Galway."),
            ("00:13:55", "Interviewer", "Was the Sinn Féin the Republican courts, and the Dáil was the other one? How about—wasn't there Dáil courts as well?", ""),
            ("00:14:05", "Pat Mannion", "Sinn Féin then disappeared partly—and Dáil Éireann. Dáil Éireann took over and formed their own government when they had translated to Dáil Éireann. That's what caused the trouble down there now.", ""),
            ("00:14:37", "Interviewer", "And what did you think of the boundary at that time?", ""),
            ("00:14:40", "Pat Mannion", "It shouldn't be in it at all.", ""),
            ("00:14:42", "Interviewer", "Your Republican Army was against it, right?", ""),
            ("00:14:45", "Pat Mannion", "There should be no British soldier on Irish soil.", ""),
            ("00:14:50", "Interviewer", "Were you against the boundary at that time? Your army, the Republican Devs?", ""),
            ("00:14:55", "Pat Mannion", "Well, of course.", ""),
            ("00:14:59", "Interviewer", "You went on the anti-Treaty side, so, in the end?", ""),
            ("00:15:02", "Pat Mannion", "Aye, I did. They were going to arrest me—because I didn't join the Free State lads. I don't know how I escaped them.", ""),
            ("00:15:23", "Interviewer", "Were the Black and Tans ever in this village?", ""),
            ("00:15:25", "Pat Mannion", "No, they were down there abroad, and they were ambushed at Marles—at the graveyard, where they had ambushers, and we had bad rifles, we had none. We were there on the public road, and firing! Like a shooting range, they fired on the lorry, and they got nothing. The Tans jumped off the lorry and there was only a big drain off the side of the road, and they were safe in it.", "Ref: Ambush at Marles (Marless, near Moylough) graveyard & Military Archives MSPC Operation Record 'Activity in Moylough, Galway'."),
            ("00:16:01", "Interviewer", "If they met an ordinary person along the road now, how would they do? Walking?", ""),
            ("00:16:07", "Pat Mannion", "Oh, they'd beat the soul out of you—laying into you on the road, and put him in jail for six months.", ""),
            ("00:16:17", "Interviewer", "For doing nothing? And didn't they—wasn't it them that burned Cork then, and all that? And Tuam!", "Ref: The Sacking and Burning of Tuam by Black and Tans and RIC on July 20, 1920, and the Burning of Cork on December 11, 1920."),
            ("00:16:29", "Pat Mannion", "The bishops were against them at that time too—and the rest of the clergy.", ""),
            ("00:16:36", "Interviewer", "Against the Black and Tans?", ""),
            ("00:16:37", "Pat Mannion", "Against the Republicans!", "Ref: The October 10, 1922 Joint Pastoral Letter of the Irish Catholic Hierarchy condemning anti-Treaty Republicans."),
            ("00:16:39", "Interviewer", "Oh yeah, yeah, yeah—pro-Treatyites.", ""),
            ("00:16:42", "Pat Mannion", "Bishop O'Connor [or Dick O'Connor of Bohola/Brierfield] gave out word to the Volunteers—the Tans were coming along behind the wall—shot, shot this man and that man, and escaped, retreating back to the hills again. He's still in the hills. And that day week, they had six lorries—six Black and Tan lorries—the week following, and the six lorries went back to England. I often heard that story, you know.", ""),
            ("00:17:17", "Pat Mannion", "Or other, those great men—Jack Fahy—they had a great ambush down in the lowlands, and shot some of them. The flames of the lorries... they had changed the boys' ammunition and had one... the flames of the lorries... in Tuam, they did great work there. And if we had the material, we'd do the same. We knew the village of Mountbellew well—we had nothing. No bombs, no hand grenades, no rifles—only an old gun.", "Ref: Jack Fahy & 4th (Tuam) Brigade / North-East Galway Active Service Unit operations (see MA/MSPC/RO/273)."),
            ("00:18:06", "Interviewer", "And do you remember then the War of Independence and the Civil War?", ""),
            ("00:18:10", "Pat Mannion", "The Civil War then—we fought the war, first fought the Tans, then the Free State lads in the barracks. They executed seventy-seven [77] of the best men in the whole country.", "Ref: The 77 official executions of Republican prisoners by the Free State government between November 1922 and May 1923, including 11 executed at Tuam Barracks on April 11, 1923."),
            ("00:18:21", "Interviewer", "The anti-Treatyites, is it?", ""),
            ("00:18:25", "Pat Mannion", "Free State government—77 best men in the country.", ""),
            ("00:18:27", "Interviewer", "Had the pro-Treatyites arms? No, none of you had arms, had you? Had the pro-Treaty ones arms, you know, had they a lot of arms? Like ye anti-Treatyites, ye had no arms, ye hadn't, during the Civil War?", ""),
            ("00:18:42", "Pat Mannion", "We hadn't, but the other side—", ""),
            ("00:18:44", "Interviewer", "Ye hadn't—had they pro-Treaty arms?", ""),
            ("00:18:48", "Pat Mannion", "We had no arms, but the British helped them—pro-Treaty side—and shipped them, and used them, and ambushed the Free Staters' places. And there was some places going on and on, killing, they killed on both sides, and then there was some sort of agreement drawn up between them in Dublin, and they settled down after that.", "Ref: British artillery and small-arms supply to the Provisional Government in June 1922, and Frank Aiken's May 24, 1923 'Dump Arms' ceasefire order."),
            ("00:19:15", "Interviewer", "And can you remember the Civil War?", ""),
            ("00:19:17", "Pat Mannion", "Well, wouldn't I? That's all I know about it—tell us about the first Sinn Féin government, and the first Dáil Éireann, the Sinn Féiners, and all over the world.", "Ref: The First Dáil Éireann, convened January 21, 1919."),
            ("00:19:33", "Interviewer", "The Irish Free State—is that after that?", ""),
            ("00:19:36", "Pat Mannion", "Aye, the Irish Free State.", "Ref: Establishment of Saorstát Éireann / Irish Free State on December 6, 1922."),
            ("00:19:37", "Interviewer", "And were they a good government? Any good?", ""),
            ("00:19:41", "Pat Mannion", "No good the first day, and no good today!", ""),
        ],
    },
    "Part 3: Local Anecdotes, Smuggling & The Bicycle Accident": {
        "era": "Local Stories | [00:19:56 – 00:23:32]",
        "summary": (
            "Pat recounts cross-border smuggling/poteen fines (£50–£60), a night trip to Taylor's house in Dublin "
            "where he met an old professor, the Ruttledge & Woods cart company, and a downhill bicycle crash "
            "with broken brakes."
        ),
        "dialogue": [
            ("00:19:56", "Interviewer", "Will you sing a song now?", ""),
            ("00:19:59", "Pat Mannion", "That’s all I know. [Interviewer: Are you starting a song now?]", ""),
            ("00:20:11", "Pat Mannion", "They used to fine some people going down to the North, bringing up cheap stuff, some shopkeepers. And there was a certain shopkeeper, and he was bringing up—loaded all the stuff, poteen [or contraband]—and they fined him £50 or £60. And they warned him, and he continued. And they summoned him then, and fined him. He didn't stop the trade.", ""),
            ("00:21:00", "Pat Mannion", "And we set off on another... I didn't know I was hoping the priest would come out, and I got a little break from my doctor, and I had to go to Dublin at night, to Taylor's house, and there a professor came to me—he was old, from Dublin, he was a professor—who was in the kitchen and asked him for a glass of water. And I was badly inclined to do this... seeing the man with his team out for the old reason, by the cart company, Ruttledge & Woods. And I can see him and his brother, he started the course.", "Ref: Night trip to Taylor's house in Dublin for medical care; Ruttledge & Woods cartage firm."),
            ("00:21:38", "Pat Mannion", "He came up to me and he said, 'You know your mission, this is life.' I said, 'I know nothing about your life, this is so new.' I said, 'I'll show you the way to your house, I'll see you.' And when I wasn't here that day, he said there would be kids. There was a brake I had—there was a brake, no brakes! Land, sand, hills. I was going down. The brake was gone from on the bike. And the way I did it all, I threw the leg [and heels] out. What I'd do, I'd throw the leg out on the grass, and I couldn't throw the leg out on the gravel. That's that terrain—there's no hold [traction]. 'How do you brake?' he says. 'I haven't been able to do that.' I got word with him: 'Okay, from office to you'll be killed.' The wheel could just go from me, and how only God is great! You go—don't get pushed in here! Stand, stand, stand! Good Lord!", ""),
            ("00:22:49", "Interviewer", "Skerries is up here, Skerries.", ""),
            ("00:22:51", "Pat Mannion", "You know, for your children, the public house, and up that lane, and they won't pay us.", ""),
            ("00:22:57", "Interviewer", "Oh yeah, I know what you're having—I was in there right before the end, when I was 18, 20, 19 years old. Yeah, I know the difference.", ""),
            ("00:23:03", "Pat Mannion", "I was coming down there, just passing the car, and the bike was going—I didn't know if I was going so fast—I went and picked it. I looked at Stephen Miskell [or Mannion], and I said, 'What good is this, you've no brake!' My office is in the machine. The machine did that, and we don't know the possible message. I didn't know the question, I didn't know the country, I didn't know the road.", ""),
        ],
    },
    "Part 4: Singing, Alphabet Rhyme & Mid-Tape Family Break": {
        "era": "Folklore, Ballads & Family Banter | [00:23:33 – 00:37:35]",
        "summary": (
            "Pat sings 'The Maid of the Sweet Brown Knowe' (used as his vocal calibration reference), "
            "recites the traditional Alphabetical Rhyme ('A was an archer... Zed was a zany'), and the "
            "family shares banter during a mid-tape break before Paul Mannion begins the genealogy interview."
        ),
        "dialogue": [
            ("00:23:33", "Interviewer", "Will you sing the song now?", ""),
            ("00:23:34", "Pat Mannion", "Huh? [Interviewer: Sing it?] Yeah. I sang it on the phone and it stopped—Jesus!", ""),
            ("00:23:43", "Interviewer", "Go on, away with you now. I think it's a new one. Yeah, go on, off with that.", ""),
            ("00:23:49", "Pat Mannion", "Did you ever hear 'The Maid of the Sweet Brown Knowe'?", ""),
            ("00:23:52", "Interviewer", "I do!", ""),
            ("00:23:54", "Pat Mannion (Singing)", "Come all you lads and lasses, and listen to me awhile, / I'll sing for you a verse or two which will cause you all to smile. / It is all about a young man I am going to tell you now, / How he lately came a-courting the Maid of the Sweet Brown Knowe.", ""),
            ("00:24:27", "Pat Mannion (Singing)", "Said he, 'My pretty fair maid, will you come along with me? / We’d both go off together, and it’s married we would be. / We’d join our hands in wedlock, and since speaking to you now, / And I'll do my best endeavors for the Maid of the Sweet Brown Knowe.'", ""),
            ("00:24:44", "Pat Mannion (Singing)", "She said, 'Kind sir, excuse me, I’d rather offer well—' [Spoken: Good—'I'll make you offer well.'] She said, 'Kind sir, excuse me, I’ll tell the truth to you, / I'll spend another season at the foot of the Sweet Brown Knowe.'", ""),
            ("00:25:23", "Pat Mannion (Singing)", "Said he, 'My pretty fair maid, how can you say so? / Look down in yonder valley where my crops do gently grow. / Look down in yonder valley where my horses and my ploughs / Are at their daily labor for the Maid of the Sweet Brown Knowe.'", ""),
            ("00:25:42", "Pat Mannion (Singing)", "'Oh, if they're at their daily labor, kind sir, she's not for me! / I've heard of your behavior, I have indeed,' said she. / 'There is an inn where you call in, I've heard the people say, / Where you've rap and call and pay for all, and go home by the break of day.'", ""),
            ("00:26:08", "Pat Mannion (Singing)", "'Oh, if I rap and call and pay for all, the money is all my own! / I'll spend none of your fortune, for I hear you have got none. / You thought you'd break my poor heart by talking with me now, / But I'll leave you where I found you, at the foot of the Sweet Brown Knowe!' [Spoken: Thank you, sir.]", ""),
            ("00:26:42", "Pat Mannion (Alphabetical Rhyme)", "A was an archer who shot at a frog / B was a butcher who kept a bulldog / C was a captain all covered with lace / D was a drummer who played with much grace / E was an earl with pride on his brow / F was a farmer who followed the plough / G was a gamester who had good luck / H was a hunter who hunted the buck / I was an Irishman who played about town / J was a joiner who built up a house / K was a king so mighty and grand / L was a lady who had a fair hand / M was a miser both hoary and old / N was a noble who wanted his gold / O was an organ man who played about town / P was a parson who wore a black gown / Q was a queen so mighty and grand / R was a razor man who a lot of women met... [Spoken: What’s the next one? Woman: S!] / S was a sailor both hoary and old / T was a tinker who wanted his gold... [Woman: U!] U, V, W, X, Y, and Zed... So mighty and grand / Zed was a zany who looked a great fool. [Spoken: I don't know it all.]", "Acoustic calibration anchor for Pat Mannion's East Galway consonants & dentalised t/d."),
            ("00:30:11", "Family (Mid-Tape Break)", "I agree with that—don't protect my boy... And they are living over nothing, like a little man... That's all, so me and father... You should see it, you never use it—you thought you'd have to after seeing as a proof that you never...", "Family conversation & background TV/radio audio during the mid-tape pause."),
            ("00:32:47", "Family (Mid-Tape Break)", "I shall do whatever I like, and you shut up your face! — Come on, you're not coming to the pub tonight. — Hang on... — I know, just 88 pence age! Where do you think I get that money? You must be thick in the head if you think I'm going to get money like that spent on you! I hardly have enough money for myself. — No, and I don't care. — Did you like it there? ... The way the teacher said, not really loud, but just the way they were.", "Spoken banter among the younger family members during the tape pause."),
            ("00:34:08", "Family (Mid-Tape Break)", "I forgot my matches! Did you hear me? Did you see one? Okay... Hello, have you heard that? ... No, exactly what I don't... behind, I can't talk.", "Family conversation while resetting the cassette recorder."),
            ("00:37:07", "Paul Mannion & Family", "No, wait a minute—don't start in the middle part! What exactly do you want? Whoever the name—his father and mother, and that. — You're better off starting at the beginning, well, you know, and you have to go on then to really ask him! — Yeah, and you listen. — Yeah, now what I want to know, Pat, is all the family down on the Mannion side, shall we say.", "Paul Mannion sets up the formal genealogy recording with Pat Mannion."),
        ],
    },
    "Part 5: Mannion Family Genealogy & 19th-Century Eviction History": {
        "era": "c. 1766–1982 | [00:37:35 – 01:05:55]",
        "summary": (
            "Recorded on New Year's Day 1982 with nephew Paul Mannion: full unabridged account of "
            "the Mannion family of Annaghmore East & West (Parish of Moylough, Barony of Tiaquin), "
            "the battering-ram evictions, the £80 gold land purchase, Ahascragh headstones, Sir Henry "
            "Grattan-Bellew, Father Tom Rowan, and emigration to Pittsburgh, Philadelphia, New York, and England."
        ),
        "dialogue": [
            ("00:37:35", "Paul Mannion", "Your father now, for instance, was William Mannion.", ""),
            ("00:37:50", "Pat Mannion", "William Mannion.", ""),
            ("00:37:52", "Paul Mannion", "And your mother was Margaret Higgins. She was from?", ""),
            ("00:37:55", "Pat Mannion", "Coolkeen, in Kilkerrin.", "Ref: The Higgins family of Kilkerrin / Moylough (cf. MSPC File DP4409, Thomas Higgins of Summerville, Moylough, early O/C of the Mountbellew Battalion)."),
            ("00:38:00", "Paul Mannion", "Now, um, where are they buried?", ""),
            ("00:38:07", "Pat Mannion", "Ahascragh. Ahascragh cemetery. Ahascragh.", ""),
            ("00:38:09", "Paul Mannion", "And there's a monument there—is there a monument there of some sort?", ""),
            ("00:38:13", "Pat Mannion", "New headstone up there now—new headstone, along with the old one that was in it years ago.", ""),
            ("00:38:18", "Paul Mannion", "Yeah. Well, who was William Mannion's father then again before that?", ""),
            ("00:38:22", "Pat Mannion", "William Mannion's father was Thomas Mannion.", ""),
            ("00:38:25", "Paul Mannion", "Thomas Mannion. That'll be your grandfather?", ""),
            ("00:38:29", "Pat Mannion", "Grandfather. I never knew him.", ""),
            ("00:38:32", "Paul Mannion", "Yeah. Well, was he born here in Annaghmore West, in Sliabh [the mountain/bogland]?", ""),
            ("00:38:36", "Pat Mannion", "No, he was born in Annaghmore East, a mile from here—another property. And there was an eviction, and the bailiffs came to evict my grandmother. I knew my grandmother, because I didn't know my grandfather—he was dead before I was born, I suppose. So I knew my grandmother well.", ""),
            ("00:39:01", "Pat Mannion", "The bailiffs came to my grandmother, and my father was a baby in the rocking cradle in the kitchen. And he wanted her to get outside the door, and he put the lock and the chain on the door and locked it.", ""),
            ("00:39:16", "Paul Mannion", "In the eviction.", ""),
            ("00:39:17", "Pat Mannion", "And she wouldn't go. And they took the father and the cradle and left it abroad on the dunghill! And in those years, the dunghill was a few yards from the door.", ""),
            ("00:39:29", "Paul Mannion", "At that time.", ""),
            ("00:39:32", "Pat Mannion", "Yeah. And finally she wouldn't move. She didn't—but that didn't happen to the child she reported. And the next thing that happened, he walked away, and she had him under observation for half a mile—radius of half a mile from the house. There's no bushes or no trees since that time.", ""),
            ("00:39:56", "Paul Mannion", "I know, yeah.", ""),
            ("00:39:58", "Pat Mannion", "And she kept him under observation until she got him back to put the father, the baby, and the cradle back in the kitchen again. Well then, I don't know was it six months or twelve months afterwards, the bailiff—the sheriff—came, and the battering ram, and bulldozed the house! And he ordered—'Dump it in thatch!'—and brought men over to put it in the ditch, and the two beds... and he went back to the Hill of Dangan and he brought...", "Ref: Post-Famine / Land War battering-ram evictions in Annaghmore East, Parish of Moylough."),
            ("00:40:31", "Paul Mannion", "Who was in that house?", ""),
            ("00:40:34", "Pat Mannion", "He brought James Holden—they said he was a good holder—and he paid for it in gold. And they settled down the house that night; on the second night, the children stayed, and broke the windows, and the kitchen was stripped to the joists.", ""),
            ("00:40:55", "Pat Mannion", "And Patsy Jordan—Jim Holden's father—he then came there, and Patsy Jordan... I knew Patsy before he died, and my father had an argument with him one time at the fair. Patsy was the ringleader, it appears. Patsy came to visit him in the morning: 'Well, Mannion, how do you like your new home?' — 'I'm not sure. One morning I'll send out for you like you did to me the other day, you see this...' — and my father had to run out! Oh, a terrible bad—terrible bad man, terrible bad.", ""),
            ("00:41:32", "Pat Mannion", "Anyway, those are the sort of people they were—they were evicted from the village. Would the poor Mannion know they'd got their own way? Well, I suppose there were no lawyers that time. There was a bailiff or something—a land agent—and all you had to do was go to the landlord, and he'd give you the receipts and change your name.", ""),
            ("00:41:55", "Paul Mannion", "Yes, yes, yes.", ""),
            ("00:41:56", "Pat Mannion", "'Well, you give me your name and your money,' he says, 'I'll get the money for you.' And I understand that's what I was told: my grandfather paid for that holding in gold. I think it was £80 at that time—a lot of money.", ""),
            ("00:42:13", "Pat Mannion", "However, it went along, I don't know how many days, and Patsy Holden made the arrangements, and he got his money. And he came back to the road. He went, again, whatever way he heard about this place here—Annaghmore West—being up for sale, and he bought this place here, and I don't know what he paid for it. See?", ""),
            ("00:42:35", "Pat Mannion", "And he had a pretty big family. He had a brother, Tom Mannion; he had a brother, Martin Mannion, in Pittsburgh. Tom was in New York; Tom lost a leg, and he was partly an invalid—he was a heart-break, they tell me. And he had Jim Mannion. So the father got married—grew up here, had no house then, he got married to Margaret Higgins from Coolkeen, Kilkerrin. And the father's brother Jim Mannion was in the house.", ""),
            ("00:43:10", "Pat Mannion", "And she got a little fortune, and she came in there, and it was a fortune of £50. And he was a great—the father was a great man to be in the bog in the morning. She had three sisters more along with that, and he was a great man in the years of cutting turf in the bog. This is the one, this is Gillian, and Mary Fahey of Virginiatown [or Barnaderg]—three sisters.", ""),
            ("00:43:39", "Paul Mannion", "Yeah. Well, those ones now you said that were in America—did they marry?", ""),
            ("00:43:43", "Pat Mannion", "Tom—Tom was married, but Martin—Martin was married, but had no family.", ""),
            ("00:43:48", "Paul Mannion", "And you lost total track of them now? You lost track of the family?", ""),
            ("00:43:51", "Pat Mannion", "Lost track! Sure they used to write maybe at Christmas.", ""),
            ("00:43:54", "Paul Mannion", "Did you say Pittsburgh?", ""),
            ("00:43:56", "Pat Mannion", "Pittsburgh, Pennsylvania, Martin was. And Tom was in New York. And Jimmy then, the brother that was in the home place here—after the father got married—he went to America, to Pittsburgh too.", ""),
            ("00:44:07", "Paul Mannion", "Yeah.", ""),
            ("00:44:08", "Pat Mannion", "And he had a big family in the end, but there was no connection between them much, that's all.", ""),
            ("00:44:14", "Paul Mannion", "Can I take you back now further? You mentioned Thomas Mannion in Annaghmore East, is it you said?", ""),
            ("00:44:20", "Pat Mannion", "Yeah.", ""),
            ("00:44:21", "Paul Mannion", "That was your great-grandfather?", ""),
            ("00:44:23", "Pat Mannion", "My grandfather! My grandfather, Annaghmore East.", ""),
            ("00:44:25", "Paul Mannion", "Well, do you remember—did you ever hear of names further back?", ""),
            ("00:44:30", "Pat Mannion", "There was a lot of people with them. There were 16 houses bulldozed in Annaghmore East—that just went on that year. And I know a lot of them today, the foundations are still there.", ""),
            ("00:44:44", "Paul Mannion", "Well, you didn't know his father's name again, did you?", ""),
            ("00:44:46", "Pat Mannion", "No. I got papers here from a man—owners' names of the year—and the Bourkes, which is the same name, they were in the middle. And then the Mulrooneys in it, and Bill Mulrooney was married to my wife's sister. And his family was raised in Annaghmore East, the one place with my grandfather. And there was a William Mannion then, which—when you say from the New York houses, once saying 'my grandfather from Annaghmore East, William Mannion.'", ""),
            ("00:45:19", "Paul Mannion", "Another William Mannion.", ""),
            ("00:45:20", "Pat Mannion", "And his daughter, she was Bridget Mannion, and she was married—she married Tully in Newbridge, the big shop.", ""),
            ("00:45:29", "Paul Mannion", "Yeah, yeah. Bridget Mannion. I think there were cousins or something now?", ""),
            ("00:45:38", "Pat Mannion", "Yeah, two cousins.", ""),
            ("00:45:42", "Paul Mannion", "But Thomas is as far back as you can reach now—to your grandfather?", ""),
            ("00:45:47", "Pat Mannion", "As far back as I can go now. Yeah. Over both of them—both the Mannion kids. So he would give it to me.", ""),
            ("00:45:53", "Paul Mannion", "Oh, he did? Yeah, I've been over that different times in the book. And there's no way of ever saying that they came from England originally?", ""),
            ("00:46:05", "Pat Mannion", "Frank—Mick Frank here, the old man, Mick Mannion—he told me his grandfather came from England. And he must be a Mannion of the same name. He's descended somehow. And that's called the Ring of Moylough.", ""),
            ("00:46:15", "Paul Mannion", "Well, was Mick connected at all with your own?", ""),
            ("00:46:23", "Pat Mannion", "No connection. No connection with family ties. Because his grandfather came from England, and married here beyond.", ""),
            ("00:46:26", "Paul Mannion", "I see, yeah. And he had lived in Patchway [or Belclare/Ballygar]? John was another brother, and they had a sister. Now, you mentioned the men who went to Pittsburgh, but you mentioned two or three ladies there who went—Mrs. Fahey, I think you said, was one of them. Tell us all those names again.", ""),
            ("00:46:48", "Pat Mannion", "My mother's sisters then: Bridget Kilgannon was one. She was Bridget Higgins. Winnie Higgins was married to Willie Gilmore. Bridget Higgins was married to Tom Kilgannon. Mary Fahey was married to John Fahey, a neighbor, and they went to England, and they got married out there. And she brought home the family and a new team, and she had them all—all her boys—live under John Jordan, in her late seventies. And there was a simple girl among them, Sally—a simpleton in the family. She was the last.", ""),
            ("00:47:33", "Paul Mannion", "Well, to come up now to your own family, I think there's no need to ask you about it—I know it all myself, but maybe no harm to see your version of it. To name your own family then, in the order of birth, shall we say, from the oldest down, and where they all went.", ""),
            ("00:47:49", "Pat Mannion", "My oldest sister Delia—I don't know what age she was, she went to America in 1908. She was married, and she was Mrs. McMenamin. McMenamin. She went to America in 1908. And the boss, a local lad, Jim Higgins, came there at that time, and the passage was £8. So she went to America at that time.", ""),
            ("00:48:17", "Paul Mannion", "From... did she go from Cobh or Galway?", ""),
            ("00:48:20", "Pat Mannion", "Oh, I couldn't tell you where she went from at that time—no.", ""),
            ("00:48:29", "Paul Mannion", "And the other girl—went to Philadelphia, was it?", ""),
            ("00:48:32", "Pat Mannion", "She went to New York. And after a number of years then, she changed from New York to Philadelphia.", ""),
            ("00:48:40", "Paul Mannion", "Yeah.", ""),
            ("00:48:41", "Pat Mannion", "Brother Martin then went in 1910, and he worked a few years in America, and he was foreman with the misses before he left here. And finally he was in Philadelphia. And he changed—he was in New York then, and he went out to Philly. And my sister Delia followed him after another year.", ""),
            ("00:49:08", "Pat Mannion", "My brother Brian then came along and he went to America in 1912, and he went to Philadelphia. Yeah. And he lived with his brother there for years, and he got married, and he married a girl from Moycullen.", ""),
            ("00:49:23", "Pat Mannion", "My brother Jim then went in the 1940s, and he stopped with his brother Martin there for some years, and he never married. And when the family got grown and grew up, he changed, and went into digs somewhere in 1940.", ""),
            ("00:49:44", "Paul Mannion", "Yeah. Um, do we miss any of the girls now going to America there? No. Delia was the only one, isn't it?", ""),
            ("00:49:52", "Pat Mannion", "Delia was the only one to America.", ""),
            ("00:49:56", "Paul Mannion", "I had another sister? She married Pat Reilly.", ""),
            ("00:49:59", "Pat Mannion", "Oh, the sisters at home now—that was Mary! Margaret married Pat Reilly, and my other sister Mary married his brother John Reilly. And she's living yet—in all my family, they're dead now, but my sister.", ""),
            ("00:50:15", "Paul Mannion", "Yeah. And Thomas?", ""),
            ("00:50:18", "Pat Mannion", "Thomas went to America after England for years. He was only 14 when he went out to the pits on the hillside. Yeah. And he worked in the town of Bolton for a couple of years, and he changed his digs then and he went down to the coal pits. And he was 16 years old coming home. And he came home then, and when he came home, he liked the country much better than England. He stayed for a few years in the bog at home, and got married, and went into a place where they had a bog with them.", ""),
            ("00:50:59", "Paul Mannion", "And Uncle John?", ""),
            ("00:51:00", "Pat Mannion", "And my uncle John then was in England for years, and he ran a club house—", ""),
            ("00:51:05", "Paul Mannion", "Your brother John, that is now.", ""),
            ("00:51:07", "Pat Mannion", "My brother John, yeah. He ran a club house there for years; he worked at the ironworks.", ""),
            ("00:51:11", "Paul Mannion", "Where was he in England?", ""),
            ("00:51:13", "Pat Mannion", "Dewsbury. He worked in Dewsbury forge for years—rolling the bar of red iron, nothing on him only light singlets! You'd say, 'What's the matter with you, to wear no clothes?' — 'Yes, yes, yes.' And let you over there... the heat was not much!", ""),
            ("00:51:37", "Paul Mannion", "What part of England was it again?", ""),
            ("00:51:39", "Pat Mannion", "Dewsbury—Warrington somewhere? Dewsbury forge.", ""),
            ("00:51:43", "Paul Mannion", "Yeah. And then he took over—he went into managing a club house?", ""),
            ("00:51:48", "Pat Mannion", "And the club house was so crowded, and he'd be in it in twelve months, that's happy.", ""),
            ("00:51:55", "Paul Mannion", "Yeah. He came home and bought a pub?", ""),
            ("00:51:56", "Pat Mannion", "He came home then. His brother Jim came home from America at that time. And that public house of ours was up for sale.", ""),
            ("00:52:08", "Pat Mannion", "John—his brother John was buying this public house in Moylough. And the brother Jim fixed up all the deed, and he went back to America. And when he was in America, they had the pub up, and his brother John completed the deed for him in the pub in British [money]. Yeah. And John got married then in the public house in Moylough, to Miss Croughwell, and then she died.", ""),
            ("00:52:44", "Paul Mannion", "Yeah. Now, um, that was my father. Was he the youngest of the boys? I think it was.", ""),
            ("00:52:52", "Pat Mannion", "He was the youngest of the boys, and our sister Mary, Mrs. Reilly, the one that lived.", ""),
            ("00:52:56", "Paul Mannion", "Yeah. Mrs. John Reilly. She was the one that lived. Yeah. And he married in Moylough.", ""),
            ("00:53:02", "Pat Mannion", "So my brother Mike then, he lived here—he was staying, they got married, and my brother's year of marriage... we got to know about this place here and matched it between them. He went down to his shop in Tuam, and we paid some money on the house to get in there. And I think it was just a rule [customary tenant-right arrangement].", ""),
            ("00:53:31", "Paul Mannion", "Now, then there was yourself at last—you left yourself out! You married in 19...?", ""),
            ("00:53:34", "Pat Mannion", "Shh! I won't tell you what year it was!", ""),
            ("00:53:39", "Paul Mannion", "Well, anyway, please God, when we get this tape recording and all up, we'll let you hear it again. But I'm sure it's something you've never done is to count how many people are developed from the original Thomas Mannion that you mentioned. Is there any way you'd guide me on that now? Say take Thomas Mannion and his wife—what did you call her maiden name?", ""),
            ("00:54:04", "Pat Mannion", "Take Thomas Mannion—that's my grandfather.", ""),
            ("00:54:07", "Paul Mannion", "Yeah.", ""),
            ("00:54:08", "Pat Mannion", "Bridget Kilgannon.", ""),
            ("00:54:09", "Paul Mannion", "And Bridget Kilgannon. Bridget Kilgannon. That's as far back as we can go. And that couple now, how many in family had that couple?", ""),
            ("00:54:18", "Pat Mannion", "Well, there was Martin, Tom, Jim, and Annie, Jude, and... you said Martin, Thomas, James, Honor, Jude, Tom, James—it was the family of the sons.", ""),
            ("00:54:45", "Paul Mannion", "Yeah. Mrs. Costello then, Jude. There was Jude, yeah. Which Costello was that?", ""),
            ("00:54:54", "Pat Mannion", "Up here above Moylough, near Mountbellew—Costello's in Ballymacward [or Cooloo/Menlough].", ""),
            ("00:55:01", "Paul Mannion", "Yeah. And Honor—Honor you said?", ""),
            ("00:55:04", "Pat Mannion", "Honor—Honor then was married to Fahey in Barnaderg [or Briarfield]. And Mary was married to Pat Fahey—that's Mary's husband, in Barnaderg, Tuam. That's all I knew of the family.", ""),
            ("00:55:19", "Paul Mannion", "I'm sure there's no way you'd be able to tell me how many in family each of those had.", ""),
            ("00:55:23", "Pat Mannion", "Well, Mary Fahey had Pat, Denis, Martin, Thomas, and I think she had two daughters if she hadn't three.", ""),
            ("00:55:35", "Paul Mannion", "And that was Mrs. Costello now?", ""),
            ("00:55:36", "Pat Mannion", "No, Mrs. Fahey, Tuam.", ""),
            ("00:55:37", "Paul Mannion", "Mrs. Fahey, sorry. The other woman?", ""),
            ("00:55:41", "Pat Mannion", "Costello. Mrs. Costello had Martin, and I didn't know any more of the family in Mrs. Costello's family.", ""),
            ("00:55:50", "Paul Mannion", "How many do you think she had about? How many about had she?", ""),
            ("00:55:52", "Pat Mannion", "I couldn't tell you any more than Martin, a young Martin. Yeah. And I don't know—Honor then, that was married to Fahey in Briarfield, she was married to Cunniffe first. And she had a son and a daughter with Cunniffe—that's my aunt, you know.", ""),
            ("00:56:12", "Paul Mannion", "Yes, yes, yes.", ""),
            ("00:56:16", "Pat Mannion", "Honor Fahey. Her husband died, and she married a man called Walsh, and she had a son with Walsh—Tommy Walsh was his name. And he died, her husband died, and she married William Fahey then, and she had Michael, Sarah... Sarah, she had another—she had a son who went to America, the whole lot.", ""),
            ("00:56:46", "Pat Mannion", "Michael, Sarah—Sarah's living yet in Lackagh. And Michael is a big job.", ""),
            ("00:57:01", "Paul Mannion", "And who's Katie now? She's a Mrs. who?", ""),
            ("00:57:05", "Pat Mannion", "Meenaghan's daughter, with the third husband.", ""),
            ("00:57:08", "Paul Mannion", "Yeah, what's her name now?", ""),
            ("00:57:10", "Pat Mannion", "She's in Lackagh too, she's a Fahey—those two brothers, you know, from the Ridge, and the other Ridge when she was living there, married to a Mannion—Mrs. Fahey in Lackagh. Lackagh, aye.", ""),
            ("00:57:25", "Paul Mannion", "Well, you've got the girls now. What about the boys—how many in family had each of those, can you say?", ""),
            ("00:57:30", "Pat Mannion", "Well, Honor Fahey had one boy with the first husband, and she had another boy with the second husband, and she had a boy in England with the first one.", ""),
            ("00:57:46", "Paul Mannion", "Yeah. But to go to the family of boys that was in Thomas Mannion's family—you had James and what did you mention there, I forget the different names you called those. Anyway, I think it's something you'd never be able to give me all the names of them, I'm sure. But they never married, did they?", ""),
            ("00:58:04", "Pat Mannion", "Well, that's what my grandfather said, no.", ""),
            ("00:58:07", "Paul Mannion", "Yeah, you know this woman's—say Mrs. Fahey's sisters now, or Mrs. Walsh's brothers—you mentioned three girls: Jude, Annie, and Mary. They were your three aunts.", ""),
            ("00:58:22", "Paul Mannion", "Your three aunts. So you had so many uncles then. What are the names of the men again in the family? You mentioned four or five there, I think—four anyway.", ""),
            ("00:58:37", "Pat Mannion", "Well, they're all gone now. Your uncles—on your father's side—all went abroad, they all immigrated.", ""),
            ("00:58:42", "Paul Mannion", "And you don't know how many in family they had, any of them?", ""),
            ("00:58:45", "Pat Mannion", "I don't know how many families they had abroad.", ""),
            ("00:58:47", "Paul Mannion", "Did they all go to America?", ""),
            ("00:58:51", "Pat Mannion", "The whole bunch had disappeared in this country to America. And the father stayed at home. Yeah. And as my brother said, I had never—", ""),
            ("00:59:00", "Paul Mannion", "Well, the father was the one who stayed in Ireland? That was all. And his name was William. Was he the youngest of the family?", ""),
            ("00:59:06", "Pat Mannion", "The youngest of the family then was Jimmy, and he was living in the home place here with him when the father got married. Yeah. And I couldn't tell you if it was a year he stayed with him or two years—he bought a passage and went to Pittsburgh.", ""),
            ("00:59:20", "Paul Mannion", "He went to Pittsburgh too?", ""),
            ("00:59:22", "Pat Mannion", "Yes, Jimmy.", ""),
            ("00:59:25", "Paul Mannion", "Well, your father then has—you've named them all anyway, and I think we've brought it up to date there fairly good.", ""),
            ("00:59:30", "Pat Mannion", "Aye, that's true. The three family that didn't buy the land?", ""),
            ("00:59:35", "Paul Mannion", "Yeah, yeah, they did. I remember when I was a kid now visiting the old house over here in Annaghmore, in Sliabh as you call it—you had a date was up on the barn wall, what was it?", ""),
            ("00:59:48", "Pat Mannion", "Oh, in 1914.", ""),
            ("00:59:49", "Paul Mannion", "Was it the date the house was built?", ""),
            ("00:59:52", "Pat Mannion", "No, the date was built on the outhouses—the stable for the horses.", ""),
            ("00:59:55", "Paul Mannion", "And would you know what year that house was built?", ""),
            ("00:59:57", "Pat Mannion", "I know the year we built the barn outside the door: 1908 we had the threshing party here for three days—the men from Belclare [or Bergen], the lads.", ""),
            ("01:00:10", "Paul Mannion", "Yeah, yeah, you're very accurate because you said that date already.", ""),
            ("01:00:13", "Pat Mannion", "And then we built the stable—we built the stable afterwards in 1910 or '11.", ""),
            ("01:00:20", "Paul Mannion", "Yeah, I think it was 1910.", ""),
            ("01:00:22", "Pat Mannion", "And we built the cow-house then up from that, 1914. And I got a mason—Thomas Hession, one-eyed—and he chiseled the name and the year, the date in it.", ""),
            ("01:00:37", "Paul Mannion", "Yeah, the sort of way... what did he use to do it? Just a chisel, sort of way?", ""),
            ("01:00:42", "Paul Mannion", "Would you have any idea of how far—at what year, and on what year about, was the house itself built? Was that house that you lived in itself, was it built by your father?", ""),
            ("01:00:55", "Pat Mannion", "It must have been—my grandfather came in and bought that house, one of the years previous to that.", ""),
            ("01:01:01", "Paul Mannion", "Oh, it was actually there?", ""),
            ("01:01:02", "Pat Mannion", "It was actually there.", ""),
            ("01:01:03", "Paul Mannion", "That's what I'm saying, I was wondering how far back that house...", ""),
            ("01:01:06", "Pat Mannion", "And the house next door to them before my grandfather came in there—she was in that corner, she was a barn. And there was some poor couple that time on the road. And Pat Mannion was in that place in the years before my grandfather bought that place—gave the barn to the young couple and two acres and a half of land out of the holding.", ""),
            ("01:01:35", "Paul Mannion", "Very good. Well now, tell me the parishes now: here in Annaghmore West of Sliabh, you were in the parish of Moylough always?", ""),
            ("01:01:43", "Pat Mannion", "Aye, the parish of Moylough.", ""),
            ("01:01:47", "Paul Mannion", "So it'd be Moylough parish records. Is it Mountbellew is the base parish, the principal parish?", ""),
            ("01:01:51", "Pat Mannion", "Moylough is the parish.", ""),
            ("01:01:54", "Paul Mannion", "Well now, when they were living in the other place in Annaghmore East, what parish was in there?", ""),
            ("01:02:00", "Pat Mannion", "Annaghmore East is in the parish of Moylough too.", ""),
            ("01:02:01", "Paul Mannion", "In the same parish?", ""),
            ("01:02:04", "Pat Mannion", "And it's spread on then—Gortgarrow [Gorteen], and some of the villages—it's in the parish.", ""),
            ("01:02:14", "Paul Mannion", "Well, that's enough now, I think we've got enough there. They were the good old days.", ""),
            ("01:02:16", "Pat Mannion", "And Father Tom Rowan was a P.P. [Parish Priest] here in my young days, and his brother James was a curate. And the brother James's father had a shop, the same. And he was stationed here and he was at the parish of Moylough, because we had Bellew—Sir Henry Grattan-Bellew in Mountbellew. And Sir Henry's father was from Bayshaw [or Bective], Bellew—he came over to the bog.", "Ref: Sir Henry Christopher Grattan-Bellew (1860–1942), landlord of Mountbellew House."),
            ("01:02:40", "Paul Mannion", "I know, yes, yes. Sir Henry was his name—Sir Henry Grattan-Bellew was his name.", ""),
            ("01:02:45", "Pat Mannion", "You read all I gave you—all those deeds, I mean, for change over there.", ""),
            ("01:02:49", "Paul Mannion", "You found it very interesting. I did. Well now, uh, the tea is ready, and Amanda wants to give us the tea. So we'll just verify now the date we're recording this on is New Year's Day, 1982. Yeah, and Uncle Pat, will you just tell me what age are you, for the record?", ""),
            ("01:03:15", "Pat Mannion", "I am eighty-eight—my eighty-first year, actually.", ""),
            ("01:03:20", "Paul Mannion", "And what year were you born?", ""),
            ("01:03:22", "Pat Mannion", "18-something... we'll find out. 1889, I think my sister Mary was born. Yeah, a year and ten months between every boy and girl in my family, my mother told me—a year and ten months from the first to the last.", ""),
            ("01:03:37", "Paul Mannion", "Well, Paul tells me from what you said, you were born in 1893.", ""),
            ("01:03:41", "Pat Mannion", "That's right.", ""),
            ("01:03:42", "Paul Mannion", "So, yeah, I know—1893. So we'll wish you a Happy New Year. Thanks, and thanks for all that information—we might get more on tape at another time.", ""),
            ("01:03:51", "Pat Mannion", "Well, God bless you.", ""),
            ("01:03:55", "Paul Mannion", "Thanks a million, Uncle Pat, God bless you.", ""),
            ("01:03:57", "Pat Mannion", "And you'll... in Mountbellew that same... big shop in Mountbellew, a lot of shops, and Father Tom Rowan stayed in Mountbellew because he had all the big shops and the big money in the parish. And he drove Moylough—it was his own Moylough, and Moylough is a parish.", ""),
            ("01:04:13", "Paul Mannion", "I heard something about Father Tom being in Tuam too.", ""),
            ("01:04:24", "Pat Mannion", "That's why Father Tom stayed in Mountbellew—for the money!", ""),
            ("01:04:28", "Paul Mannion", "Well, you know, I was trying to arrive at there, but there's no way it reaches—if you could figure out how many people are there now, originally from those two people to keep bringing it on, it would be frightening, I think, you know, to figure out the number of people.", ""),
            ("01:04:41", "Pat Mannion", "Oh, yes. Did I mention to you that the old headstone was broken up there last year?", ""),
            ("01:04:48", "Pat Mannion", "There was two in it: there is still one that's left, seventy-something years old, I think. But this one was a half-moor now [in the way], and the brother read it and brought it up to his house—it was no good, and that part was broken off on the stone.", ""),
            ("01:05:06", "Paul Mannion", "This is the old stone you found that said: 'O Lord have mercy on the soul of Thomas Mannion of Annaghmore, November the 17th, 1829, aged 63'—mostly. And 'Bridget Gavin' in brackets, 'July 1823, aged 30 years.' Could that be his wife?", ""),
            ("01:05:30", "Pat Mannion", "That's what I don't know—it possibly was.", ""),
            ("01:05:36", "Paul Mannion", "'This monument was erected by his son, Martin Mannion, for him and posterity.' That's interesting, though, isn't it?", ""),
            ("01:05:45", "Pat Mannion", "Yeah, well that's what the stone was broken up on.", ""),
            ("01:05:47", "Paul Mannion", "Thanks, Bill—Bill Mannion is the source of that information.", ""),
        ],
    },
    "Part 6: Closing Tea Break, Uilleann Piping & Farewell to America": {
        "era": "January 1, 1982 | [01:05:56 – 01:13:27]",
        "summary": (
            "Full spoken conversation around the New Year's Day tea table with William, Amanda, Paul, "
            "and Pat—discussing the cassette recorder, a Mayo/Connemara visitor who traced the family back "
            "four generations, and a relative whose first wife died in China—followed by Gregory Mannion on the "
            "Uilleann pipes ('The Shaskeen' and 'The Gallowglass') and Paul's farewell message to America."
        ),
        "dialogue": [
            ("01:05:56", "Family & Pat Mannion", "We weren't under Mr. Mannion's... We must get out of his way as soon as we get home. — I'm not sitting in the middle. — Yeah, then you have to just stand sideways. — You made a promise to me in the morning. — Can't you buy me a cup now? — Here, Pop, sit up here! Pop, sit up here. William, sit here. — I'd have a cup for ten New Year's Days, that one!", "Family seating and tea banter around the kitchen table."),
            ("01:06:28", "Pat Mannion & Family", "Is that bloody yoke switched off? — No, I was listening to the tape, and I said, 'Oh, it's off the quay!' — I'll tell you all the same, he's got a few of my names in the middle... Sally, we're having trucks from your front, they're new, the ones we found timber.", ""),
            ("01:07:45", "Family & Pat Mannion", "That was the most interesting last thing I've ever done—this family, the whole family... And it would never have happened this way, except that they came to the door. The family had come home and brought home this positive journey. And it seemed to have been safe for God, and the quality was very good in it. But he asked all the questions, and I was trying to copy him down now. He asked all the neat questions, and he brought that—the family that visited here, I think it was from County Mayo, back four generations. Do you know something you think is impossible in the way they get some people to talk? It's impossible to get that attention.", "Discussing a visiting relative from County Mayo who traced the family tree back four generations."),
            ("01:08:50", "Pat Mannion & Family", "Right, I was with a priest down in Connemara a few years ago—the first time I was there—and he made a fortune. We went down to all the doors in Connemara, and got all the history, we went down to everything. And when I wrote to America, and got in contact with the old relations... Look at what gave me love to know about the last generation, and no other relations than we were. His father was married twice—the first wife died in China.", "Pat recalls visiting Connemara with a priest to collect oral history and writing to American relatives."),
            ("01:10:16", "Paul Mannion", "Hello everyone, this is Paul Mannion here. Um, I'm going to introduce you just to a few tunes by my brother Gregory—he's sitting on the other side of the room.", ""),
            ("01:10:26", "Gregory Mannion", "Hello everyone, I'm Greg, and I'm just going to play a couple of tunes. The first one is 'The Shaskeen' [Sean Lee], and the second one is called 'The Gallowglass' [Gay Gardens].", ""),
            ("01:10:36", "Paul Mannion", "So you just give me a chance to get the tape recorder ready here, and sit back and enjoy yourselves.", ""),
            ("01:10:42", "Music", "[Traditional Uilleann piping performance by Gregory Mannion plays until 01:12:12]", ""),
            ("01:12:35", "Paul Mannion", "Hello everyone. Uh, I hope you're giving those parents of ours a good time, and uh, maybe we can get over to see ourselves sometime. Um, yeah, that's the same goes for me—don't let them spend too much money because we need something to get back! No, we hope to be over there ourselves soon enough, and if you can get an opportunity to come over here again, be happy to see you all.", ""),
            ("01:12:45", "Paul Mannion", "And there's not much you can say on a tape when you're not looking face-to-face at the person you're talking to, because it makes it a bit awkward—it looks a bit stupid sitting here in the sitting room talking to nobody, but you know you'll understand.", ""),
            ("01:13:08", "Paul Mannion", "So um, we've been trying to get them used to listening to American accents here over the last week or so. We told them not to get used to being called 'Kitty' and 'Wally.' And so you make sure that you get the bit of Irish accent in, or they won't know what you're talking about.", ""),
            ("01:13:27", "Family", "Okay. Bye everyone! Goodbye for now then!", ""),
        ],
    },
}

# ---------------------------------------------------------------------------
# DATA: PERIOD-APPROPRIATE IMAGES (UNIFORMS, MEDALS, WEAPONS & LOCATIONS)
# ---------------------------------------------------------------------------
TIMELINE_EVENTS = [
    {
        "id": "1829_headstone",
        "year": "Nov 17, 1829",
        "title": "Death of Thomas Mannion & Old Ahascragh Graveyard",
        "place": "Ahascragh Cemetery, Co. Galway",
        "lat": 53.3978,
        "lon": -8.3364,
        "transcript_ref": "Part 5 [00:38:07 & 01:05:06]",
        "audio_sec": 3906,
        "quote": "O Lord have mercy on the soul of Thomas Mannion of Annaghmore, November the 17th, 1829, aged 63... This monument was erected by his son, Martin Mannion, for him and posterity.",
        "context": (
            "Thomas Mannion (b. c. 1766) of Annaghmore East is the earliest ancestor inscribed on the Mannion stone "
            "at Ahascragh Cemetery, alongside Bridget Gavin (d. July 1823, aged 30). Prior to the Great Famine, East Galway "
            "tenant farmers lived under the estate landlord system, burying their dead at historic Ahascragh."
        ),
        "archive_ref_title": "Military Archives Roll MA/MSPC/RO/267 — Ahascragh & Ballygar Company",
        "archive_ref_text": "Ahascragh formed an IRA Company within the 2nd (Ballygar) Battalion, 3rd (South Roscommon) Brigade (132 all ranks).",
        "archive_ref_url": "http://mspcsearch.militaryarchives.ie/docs/files/PDF_Membership/8/MA-MSPC-RO-267.pdf",
        "gallery": [
            (
                "Location (1829)",
                "Ahascragh_-_geograph.org.uk_-_1038641.jpg",
                "Ahascragh Village, Co. Galway",
                "View of main street stone buildings in Ahascragh, the historic burial parish of Thomas Mannion (d. 1829) and Bridget Gavin (d. 1823).",
            ),
            (
                "Location (1829)",
                "Ahascragh_bridge_-_geograph.org.uk_-_1038629.jpg",
                "Ahascragh Stone Bridge over the Bunowen River",
                "Three-arch cut-limestone bridge leading into Ahascragh village and the old cemetery grounds.",
            ),
        ],
    },
    {
        "id": "1860_evictions",
        "year": "c. 1850s–1880s",
        "title": "Battering-Ram Evictions in Annaghmore East",
        "place": "Annaghmore (East & West), Parish of Moylough",
        "lat": 53.4735,
        "lon": -8.5620,
        "transcript_ref": "Part 5 [00:38:36 – 00:42:30]",
        "audio_sec": 2316,
        "quote": "The bailiffs came to my grandmother, and my father was a baby in the rocking cradle... Six months afterwards, the sheriff came with the battering ram and bulldozed the house! Sixteen houses were bulldozed in Annaghmore East that year.",
        "context": (
            "During the post-Famine clearances and Land War era in County Galway, sheriff's eviction brigades used "
            "timber battering rams and crowbar squads to level tenant cottages. Pat Mannion recounts how his infant father "
            "William was put out in his cradle before grandfather Thomas paid £80 in gold for a holding in Annaghmore West."
        ),
        "archive_ref_title": "Griffith's Valuation & 1901/1911 Census — Annaghmore East & West (Moylough)",
        "archive_ref_text": "Documents the Mannion, Higgins, Mulrooney, and Fahey holdings under landlord Sir Henry Grattan-Bellew in Moylough.",
        "archive_ref_url": "https://www.askaboutireland.ie/griffith-valuation/",
        "gallery": [
            (
                "Eviction (c. 1888)",
                "Irish_eviction_scene,_c._1888_(22713809624).jpg",
                "Battering-Ram Eviction Brigade (Lawrence Collection, 1888)",
                "Bailiffs operating a tripod-mounted timber battering ram against a stone cottage wall while armed RIC constables stand guard.",
            ),
            (
                "Eviction (c. 1888)",
                "Eviction_scene,_Ireland_(22713807784).jpg",
                "Unroofed Tenant Cottage After Eviction (c. 1888)",
                "Eviction party beside a cottage stripped of its thatch and rafters—matching Pat's description of the kitchen 'stripped to the joists.'",
            ),
        ],
    },
    {
        "id": "1916_athenry",
        "year": "Easter 1916",
        "title": "1916 Rising Mobilization, Shotguns & 1916 Service Medal",
        "place": "Athenry & Mountbellew, Co. Galway",
        "lat": 53.2989,
        "lon": -8.7464,
        "transcript_ref": "Part 1 [00:01:30 – 00:03:25]",
        "audio_sec": 90,
        "quote": "We walked from Athenry to Mountbellew, and we pulled up at Frankie Brogan’s house at the bridge... We had a few shotguns—that's all we had.",
        "context": (
            "During Easter Week 1916, over 1,000 Galway Irish Volunteers mobilized around Athenry and Moyode Castle under "
            "Liam Mellows—the largest rural rising outside Dublin. Local Volunteers marching toward Mountbellew were "
            "armed almost entirely with double-barreled sporting shotguns."
        ),
        "archive_ref_title": "Military Archives File WMSP34REF2780 — Laurence Lardner (Athenry & Mountbellew)",
        "archive_ref_text": "Pension file documenting 1916–1921 Volunteer mobilization across Athenry and Mountbellew and the shortage of rifles.",
        "archive_ref_url": "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Pensions/R1/MSP34REF2780LaurenceLardner/WMSP34REF2780LaurenceLardner.pdf",
        "gallery": [
            (
                "Location (1916)",
                "Athenry_Castle_-_geograph.org.uk_-_2719684.jpg",
                "Athenry Castle & Town, Co. Galway",
                "Medieval tower house in Athenry, the main rallying town for Liam Mellows's Galway Volunteers in Easter Week 1916.",
            ),
            (
                "Medal (1916)",
                "1916_Medal.jpg",
                "1916 Rising Service Medal (Easter Week)",
                "Bronze sunburst medal depicting Cúchulainn at the GPO on a green-and-orange ribbon, awarded to 1916 Volunteers.",
            ),
            (
                "Weapon (1916)",
                "Side-by-side_double-barreled_shotgun.jpg",
                "Side-by-Side Double-Barreled Shotgun",
                "12-bore break-action sporting shotgun typical of the few firearms available to East Galway Volunteers in 1916.",
            ),
        ],
    },
    {
        "id": "1920_ballygar",
        "year": "1920",
        "title": "Ballygar Brigade Convention — Green Uniforms & Leggings",
        "place": "Ballygar, Co. Galway",
        "lat": 53.5236,
        "lon": -8.3331,
        "transcript_ref": "Part 1 [00:03:29 – 00:04:01]",
        "audio_sec": 209,
        "quote": "Then we had a convention in Ballygar—the whole of North-East Galway—and they were in uniform, some of them. It was something new to some of us, to see the green uniform with leggings.",
        "context": (
            "In 1920, the North-East Galway / 2nd (Ballygar) Battalion held a brigade convention in Ballygar to organize "
            "companies and procure arms. Volunteer officers wore dark-green serge tunics, Sam Browne belts, and leather "
            "leggings/puttees—a rare sight in rural East Galway."
        ),
        "archive_ref_title": "Military Archives Brigade Report — 3rd (South Roscommon) Brigade, 2nd Western Division",
        "archive_ref_text": "Details the 2nd (Ballygar) Battalion (132 all ranks) and 1st (Mountbellew) Battalion (64 all ranks) command structure.",
        "archive_ref_url": "https://www.militaryarchives.ie/en/online-collections/military-service-pensions-collection-1916-1923/brigade-activity-reports/brigades/3-south-roscommon-brigade-2-western-division",
        "gallery": [
            (
                "Location (1920)",
                "Ballygar_-_geograph.org.uk_-_1034688.jpg",
                "Ballygar Main Street, Co. Galway",
                "View of Ballygar town near the River Suck, host to the 1920 North-East Galway IRA Brigade convention.",
            ),
            (
                "Uniform (1916–21)",
                "Irish_Volunteers_marching_in_Dublin,_1916.jpg",
                "Irish Volunteers in Green Uniforms & Puttees/Leggings",
                "Volunteers wearing green wool service tunics, slouch hats, and wrapped puttees/leather leggings like those seen at Ballygar.",
            ),
            (
                "Medal (1917–21)",
                "Irish_War_of_Independence_Service_Medal.jpg",
                "War of Independence Service Medal (1917–1921)",
                "Bronze 'Cogadh na Saoirse' medal with 'Comhrac' (Combat) suspension bar on a black-and-tan ribbon.",
            ),
        ],
    },
    {
        "id": "1920_moylough_tuam",
        "year": "July 1920",
        "title": "Moylough Graveyard Ambush & Black and Tan Reprisals",
        "place": "Moylough & Tuam, Co. Galway",
        "lat": 53.4792,
        "lon": -8.5325,
        "transcript_ref": "Part 2 [00:15:25 – 00:17:45]",
        "audio_sec": 925,
        "quote": "They were ambushed at Moylough—at the graveyard, where they had ambushers, and we had bad rifles, we had none... The Tans jumped off the lorry and there was only a big drain off the side of the road.",
        "context": (
            "Moylough crossroads sat on the main Galway–Ballygar–Roscommon road (N63). Volunteers ambushed a Black and Tan "
            "Crossley tender near Moylough cemetery, while Crown forces sacked and burned Tuam Town Hall and shops on "
            "July 20, 1920 following a nearby ambush."
        ),
        "archive_ref_title": "Military Archives Operation Record — Activity in Moylough, Galway",
        "archive_ref_text": "Official MSPC Brigade Activity operation file logging IRA ambush and road-blocking operations in Moylough, Co. Galway.",
        "archive_ref_url": "https://www.militaryarchives.ie/en/online-collections/military-service-pensions-collection-1916-1923/brigade-activity-reports/operations/activity-in-moylough-galway",
        "gallery": [
            (
                "Location (1920)",
                "Moylough_castle_-_geograph.org.uk_-_957031.jpg",
                "Moylough Parish Landmark, Co. Galway",
                "Historic stone hall house in Moylough parish, adjacent to the Ballygar–Galway road where the graveyard ambush occurred.",
            ),
            (
                "Uniform (1920)",
                "Black_and_Tans_in_Dublin,_1921.jpg",
                "Black and Tans & RIC Patrol in Crossley Tender (1920–21)",
                "Crown forces wearing dark RIC peaked caps with khaki British Army tunics aboard an open Crossley tender lorry.",
            ),
        ],
    },
    {
        "id": "1921_mountbellew_barracks",
        "year": "1920–1921",
        "title": "Raids on Mountbellew RIC Barracks, Rifles & Pub Disarmament",
        "place": "Mountbellew, Co. Galway",
        "lat": 53.4778,
        "lon": -8.4975,
        "transcript_ref": "Part 1 [00:04:33 – 00:09:10]",
        "audio_sec": 273,
        "quote": "However, they were coming out to Hughes's pub to have a drink, and we were rushing them and we put them in two garages... Next thing I heard rattling in the day room—the bolts were drawn, they were loading inside.",
        "context": (
            "Mountbellew RIC Barracks held a heavily armed RIC and Black and Tan garrison equipped with .303 Lee-Enfield "
            "rifles and machine guns. Local Volunteers captured 14 off-duty police outside Hughes's pub and staged two "
            "night raids using the 'Constable Kelly' ruse and petrol."
        ),
        "archive_ref_title": "Military Archives Roll MA/MSPC/RO/265 — Mountbellew & Moylough Company",
        "archive_ref_text": "Lists Capt. John Clancy (Moylough), 1st Lt. Michael Bannerton (Mountbellew), and Bn. O/C James Haverty / Thomas Higgins.",
        "archive_ref_url": "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Membership/8/RO%2060%20-%20611/MA-MSPC-RO-265.pdf",
        "gallery": [
            (
                "Location (1921)",
                "Mountbellew_-_geograph.org.uk_-_1413825.jpg",
                "Mountbellew Town Street, Co. Galway",
                "Main street thoroughfare in Mountbellew where Volunteers retreated down the footpath toward Brannelly's shop under barracks fire.",
            ),
            (
                "Weapon (1920–21)",
                "Lee-Enfield_No._1_Mk_III.jpg",
                "SMLE .303 Lee-Enfield Bolt-Action Rifle",
                "Standard .303 British/RIC magazine rifle whose metallic bolt-loading rattle Pat heard through the barracks dayroom window.",
            ),
            (
                "Weapon (1920–21)",
                "Webley_Mk_VI_.455_Revolver.jpg",
                ".455 Webley Mk VI RIC Service Revolver",
                "Six-shot top-break revolver carried by RIC constables and Black and Tans when visiting local pubs.",
            ),
        ],
    },
    {
        "id": "1922_civil_war",
        "year": "1922–1923",
        "title": "Anglo-Irish Treaty Split & The 77 Civil War Executions",
        "place": "Tuam & County Galway",
        "lat": 53.5147,
        "lon": -8.8567,
        "transcript_ref": "Part 2 [00:10:00 – 00:19:45]",
        "audio_sec": 600,
        "quote": "We were all one at that time... Then they split up and accepted the Treaty. I was on de Valera's side. They executed seventy-seven of the best men in the whole country.",
        "context": (
            "Following the December 1921 Anglo-Irish Treaty, former RIC barracks were handed over to the Free State National "
            "Army and the North-East Galway IRA split. Between November 1922 and May 1923, 77 anti-Treaty prisoners were "
            "executed—including 11 men at Tuam Workhouse Barracks on April 11, 1923."
        ),
        "archive_ref_title": "Military Archives Roll MA/MSPC/RO/273 — 4th (Tuam) Brigade & Mountbellew Garrison",
        "archive_ref_text": "Documents Civil War operations against garrisons at Mountbellew and Mount Talbot under Tuam Brigade command.",
        "archive_ref_url": "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Membership/8/RO%2060%20-%20611/MA-MSPC-RO-273.pdf",
        "gallery": [
            (
                "Location (1922–23)",
                "Tuam_Town_Hall_-_geograph.org.uk_-_2466353.jpg",
                "Tuam Town Hall & Square, Co. Galway",
                "Rebuilt Town Hall in Tuam—burned by Black and Tans in July 1920 and site of the April 1923 Civil War executions.",
            ),
            (
                "Uniform (1922)",
                "Irish_Civil_War_National_Army_troops.jpg",
                "Free State National Army Soldiers (1922)",
                "Pro-Treaty National Army troops in green-khaki wool tunics and peaked caps after taking over former British barracks.",
            ),
            (
                "Weapon (1920–23)",
                "Vickers_machine_gun_crew_1917.jpg",
                "Vickers .303 Heavy Machine Gun",
                "Tripod-mounted water-cooled .303 belt-fed machine gun used from fortified upper barracks windows to rake streets.",
            ),
        ],
    },
]

# ---------------------------------------------------------------------------
# DATA: FACT-CHECKING & HISTORICAL VERIFICATION MATRIX
# ---------------------------------------------------------------------------
FACT_CHECKS = [
    {
        "Claim / Event in Transcript": "Easter 1916 East Galway Mobilization & Local Moylough / Kilkerrin Context",
        "Speaker's Statement": "Pat Mannion recounts 1916-era mobilization and marches toward Mountbellew alongside family roots in Moylough and Kilkerrin.",
        "Verification Status": "✅ Contextualized via Galway Decade of Commemoration & MSPC",
        "Source Code": "Galway Decade of Commemoration (Moylough 1916)",
        "Source URL": "https://www.galwaydecadeofcommemoration.org/content/places/the-moylough-cattle-drive-of-1916",
        "Historical Evidence & Primary Sources": (
            "Easter Week 1916 in East Galway combined Irish Volunteer mobilization with intense local land and "
            "grazing agitation around Moylough and Kilkerrin, documented in local commemoration records and "
            "Military Archives pension/activity files."
        ),
    },
    {
        "Claim / Event in Transcript": "Attacks on Mountbellew RIC Barracks & Capturing 14 Police Outside a Pub",
        "Speaker's Statement": "North-East Galway IRA captured ~14 RIC/Black and Tans in pairs coming out to a pub, locked them in garages, and later attacked Mountbellew Barracks after knocking on the door asking for 'Constable Kelly'.",
        "Verification Status": "✅ Corroborated by Military Archives (MA/MSPC/RO/265 & RIC Register)",
        "Source Code": "MA/MSPC/RO/265 & RIC Claimants Register",
        "Source URL": "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Membership/8/RO%2060%20-%20611/MA-MSPC-RO-265.pdf",
        "Historical Evidence & Primary Sources": (
            "Mountbellew RIC Barracks was a major fortified crown garrison (listed in the Military Archives RIC Compensation "
            "Claimants Register with a 2nd District Inspector and full constable complement). Membership Roll MA/MSPC/RO/265 "
            "confirms the active Mountbellew & Moylough Company (18 men under Captain John Clancy of Moylough and 1st Lt. "
            "Michael Bannerton of Mountbellew) within the 1st (Mountbellew) Battalion (64 all ranks)."
        ),
    },
    {
        "Claim / Event in Transcript": "Moylough Graveyard Ambush & Burning of Tuam",
        "Speaker's Statement": "IRA ambushed a Black and Tan lorry near the graveyard at Moylough crossroads (coming from Ballygar), and Crown forces burned Cork and Tuam in reprisal.",
        "Verification Status": "✅ Corroborated by Military Archives (Activity in Moylough)",
        "Source Code": "MSPC Operation Record: Activity in Moylough",
        "Source URL": "https://www.militaryarchives.ie/en/online-collections/military-service-pensions-collection-1916-1923/brigade-activity-reports/operations/activity-in-moylough-galway",
        "Historical Evidence & Primary Sources": (
            "Moylough sits directly on the main Galway–Ballygar–Roscommon road (N63). The Military Service Pensions Collection "
            "Brigade Activity Reports contain a dedicated operation file ('Activity in Moylough, Galway') logging IRA actions "
            "in the parish. Following an IRA ambush near Tuam on July 19, 1920, Black and Tans sacked and burned Tuam Town Hall "
            "and businesses on July 20, 1920—months before the Burning of Cork (Dec 11, 1920)."
        ),
    },
    {
        "Claim / Event in Transcript": "Ballygar Brigade Convention & East Galway IRA Organization",
        "Speaker's Statement": "'Then we had a convention in Ballygar—the whole of North-East Galway—and they were in uniform, some of them.'",
        "Verification Status": "✅ Corroborated by Military Archives (MA/MSPC/RO/267)",
        "Source Code": "MA/MSPC/RO/267 & 3rd South Roscommon Brigade Report",
        "Source URL": "https://www.militaryarchives.ie/en/online-collections/military-service-pensions-collection-1916-1923/brigade-activity-reports/brigades/3-south-roscommon-brigade-2-western-division",
        "Historical Evidence & Primary Sources": (
            "The Brigade Activity Report for the 3rd (South Roscommon) Brigade, 2nd Western Division confirms that Ballygar "
            "was the headquarters of the 2nd Battalion (132 all ranks across Ballygar, Ahascragh, Newbridge, Ballinamore, "
            "Fohena, and Killure), operating directly alongside the 1st (Mountbellew) Battalion."
        ),
    },
    {
        "Claim / Event in Transcript": "Civil War Garrison Operations at Mountbellew & 77 Executions",
        "Speaker's Statement": "The Free State took over Mountbellew barracks, anti-Treaty forces fought them, and 77 Republicans were executed.",
        "Verification Status": "✅ Corroborated (MA/MSPC/RO/273; 77 Executed Across 6 Months)",
        "Source Code": "MA/MSPC/RO/273 (4th Tuam Brigade)",
        "Source URL": "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Membership/8/RO%2060%20-%20611/MA-MSPC-RO-273.pdf",
        "Historical Evidence & Primary Sources": (
            "Tuam Brigade correspondence in MA/MSPC/RO/273 explicitly documents Civil War operations against the garrisons "
            "at Mountbellew and Mount Talbot. The figure of 77 official executions by the Free State government between "
            "November 1922 and May 1923 is exact (including 11 men executed at Tuam Barracks on April 11, 1923)."
        ),
    },
    {
        "Claim / Event in Transcript": "Catholic Bishops Condemning Republicans",
        "Speaker's Statement": "'The bishops were against them at that time too—and the rest of the clergy—against the Republicans!'",
        "Verification Status": "✅ Historically Corroborated",
        "Source Code": "Irish Catholic Hierarchy Pastoral (Oct 10, 1922)",
        "Source URL": "https://www.militaryarchives.ie/",
        "Historical Evidence & Primary Sources": (
            "On October 10, 1922, the Irish Catholic Hierarchy issued a joint pastoral letter formally condemning "
            "the anti-Treaty IRA campaign as illegitimate, excommunicating Republicans who continued armed resistance "
            "against the Provisional/Free State government, and denying them the sacraments."
        ),
    },
    {
        "Claim / Event in Transcript": "Treaty Delegation Failing to Phone Dublin Before Signing",
        "Speaker's Statement": "Arthur Griffith and Michael Collins went to London, didn't ring Dublin before signing the Anglo-Irish Treaty (Dec 6, 1921), and Lloyd George threatened 'immediate and terrible war.'",
        "Verification Status": "✅ Historically Corroborated",
        "Source Code": "Dáil Éireann Treaty Debates & DIFP (Dec 1921)",
        "Source URL": "https://www.difp.ie/",
        "Historical Evidence & Primary Sources": (
            "On December 3, 1921, the Irish Cabinet in Dublin instructed the plenipotentiaries to consult Dublin before "
            "signing any agreement. On the night of December 5–6, 1921, British PM David Lloyd George issued an ultimatum "
            "threatening 'immediate and terrible war' within three days. Under severe time pressure, the delegation signed "
            "at 2:20 AM without telephoning Dublin—a central point of contention in the Dáil Treaty Debates."
        ),
    },
    {
        "Claim / Event in Transcript": "19th-Century Battering-Ram Evictions in Annaghmore East & Higgins Family",
        "Speaker's Statement": "16 houses were leveled with a battering ram in Annaghmore East; Mannions bought land in Annaghmore West under Sir Henry Grattan-Bellew; mother was Margaret Higgins.",
        "Verification Status": "✅ Corroborated (Census, Griffith's Valuation & MSPC DP4409)",
        "Source Code": "MSPC File DP4409 (Thomas Higgins, Moylough)",
        "Source URL": "https://www.militaryarchives.ie/uploads/documents/R20-release-names.pdf",
        "Historical Evidence & Primary Sources": (
            "Griffith's Valuation (c. 1855) and the 1901/1911 Census confirm Mannion and Higgins families in Annaghmore "
            "East & West (Parish of Moylough, Barony of Tiaquin) on the estate of Sir Henry Grattan-Bellew (1860–1942). "
            "Military Archives file DP4409 records Thomas Higgins of Marless, Summerville, Moylough (early Mountbellew Bn. O/C)."
        ),
    },
    {
        "Claim / Event in Transcript": "Pat Mannion's Birth Year (1893) & Age (88) on New Year's Day 1982",
        "Speaker's Statement": "Interview recorded on January 1, 1982; Pat Mannion states he was born in 1893 and is 88 years old.",
        "Verification Status": "✅ Mathematically & Archival Consistent",
        "Source Code": "1901 Census of Ireland (Annaghmore West, Moylough)",
        "Source URL": "http://www.census.nationalarchives.ie/",
        "Historical Evidence & Primary Sources": (
            "A person born in 1893 (after January 1) would be exactly 88 years old on January 1, 1982. "
            "In the 1901 Census of Ireland for Annaghmore West (DED Moylough, Co. Galway), Patrick Mannion appears as a child "
            "in the household of William Mannion and Margaret (née Higgins) Mannion."
        ),
    },
]

# ---------------------------------------------------------------------------
# DATA: PHONETIC / DIALECT GLOSSARY (CALIBRATED WITH ALPHABET RHYME)
# ---------------------------------------------------------------------------
DIALECT_GLOSSARY = [
    ("shat at de frog / hunted de buck", "shot at a frog / hunted the buck", "Alphabet rhyme anchor: unrounded 'o' -> 'a' and dentalised 'th' -> 'd' in Pat's East Galway speech."),
    ("Zed was a zany", "Zed was a zany", "Alphabet rhyme anchor: traditional Hiberno-English letter name 'Zed'."),
    ("Montpail / Mungwilir / Mubede", "Mountbellew, Co. Galway", "East Galway rural pronunciation of Mountbellew."),
    ("Mila / My lock / Melia", "Moylough, Co. Galway", "Parish and village adjacent to Mountbellew."),
    ("Ahi Art", "Ahascragh, Co. Galway", "Historic cemetery and village south of Mountbellew."),
    ("Anahor / NF / Anak Moore", "Annaghmore (East & West)", "Townlands in the civil parish of Moylough."),
    ("Prasaparachilly / Cell machet", "Constable Kelly", "ASR distortion of the RIC constable's name during the barracks knock."),
    ("Banff's shop / banshees stopped", "Brannelly's shop", "Mountbellew main street shop whose raised footpath shielded the Volunteers."),
    ("Under the gas", "On the gadh (spree)", "Hiberno-English/Irish slang for out drinking/carousing."),
    ("Throw the heels / no hope", "Dragging heels / no hold", "Stopping a brakeless bicycle by dragging boots on the grass verge."),
]




# ---------------------------------------------------------------------------
# SESSION STATE
# ---------------------------------------------------------------------------
if "audio_start_sec" not in st.session_state:
    st.session_state.audio_start_sec = 0
if "slide_idx" not in st.session_state:
    # Default to Slide #23 (index 22) when opening slideshow if available
    st.session_state.slide_idx = 22 if len(LOCAL_SLIDES) >= 23 else 0
if "selected_event_idx" not in st.session_state:
    st.session_state.selected_event_idx = 3

USER_IMAGE_ANNOTATIONS = load_image_annotations()

# ---------------------------------------------------------------------------
# SIDEBAR: AUDIO TRACK, VIDEO SOURCE & PRIMARY ARCHIVAL LINKS
# ---------------------------------------------------------------------------
st.sidebar.markdown("## ☘️ Archive Controls")
st.sidebar.caption("Choose an audio track or video source below.")

st.sidebar.markdown("### 🎧 Audio Recording")
audio_track_map = {}
if os.path.exists(GIT_AUDIO_FILE):
    audio_track_map[f"Repo Compressed Audio ({get_file_size_mb(GIT_AUDIO_FILE)})"] = (
        GIT_AUDIO_FILE,
        "audio/mp3",
    )
if os.path.exists(CLEANED_AUDIO_FILE):
    audio_track_map[f"Local Cleaned Audio ({get_file_size_mb(CLEANED_AUDIO_FILE)})"] = (
        CLEANED_AUDIO_FILE,
        "audio/mp3",
    )
if os.path.exists(RAW_AUDIO_FILE):
    audio_track_map[f"Local Original Cassette ({get_file_size_mb(RAW_AUDIO_FILE)})"] = (
        RAW_AUDIO_FILE,
        "audio/mp3",
    )
if os.path.exists(SINGING_REF_FILE):
    audio_track_map[f"Singing Clip: Sweet Brown Knowe ({get_file_size_mb(SINGING_REF_FILE)})"] = (
        SINGING_REF_FILE,
        "audio/wav",
    )

gdrive_label = (
    f"Google Drive Archive Audio (Cached: {get_file_size_mb(GDRIVE_CACHED_AUDIO_FILE)})"
    if os.path.exists(GDRIVE_CACHED_AUDIO_FILE)
    else "Google Drive Archive Audio (Cloud Stream / Cache)"
)
audio_track_map[gdrive_label] = ("GDRIVE_REMOTE", "audio/mp3")

chosen_track = st.sidebar.radio("Select Audio Track:", list(audio_track_map.keys()), index=0)
selected_audio_path, selected_audio_format = audio_track_map[chosen_track]
st.sidebar.markdown(f"[Open Audio in Google Drive ↗]({GDRIVE_AUDIO_VIEW_URL})")

st.sidebar.markdown("---")
st.sidebar.markdown("### 🎬 Video Source")
video_source_mode = st.sidebar.radio(
    "Select Video:",
    ["YouTube Stream", f"Local MP4 ({get_file_size_mb(LOCAL_VIDEO_FILE)})"],
    index=0,
)



# ---------------------------------------------------------------------------
# IRISH TRICOLOUR ACCENT & HERO BANNER (USING SLIDE #23 AS THUMBNAIL)
# ---------------------------------------------------------------------------
st.markdown('<div class="tricolour-bar"></div>', unsafe_allow_html=True)

slide_23_uri = get_image_data_uri(SLIDE_23_PATH) if SLIDE_23_PATH else ""
if slide_23_uri:
    hero_media_html = f'<div class="hero-thumb-box" title="Featured Archive Portrait (Slide #23)"><img src="{slide_23_uri}" alt="Slide 23 Thumbnail"/></div>'
else:
    hero_media_html = (
        '<div class="hero-thumb-box" title="East Galway Oral History Archive">'
        '<div class="icon-carousel-track">'
        '<div class="icon-carousel-item">☘️</div>'
        '<div class="icon-carousel-item">🎙️</div>'
        '<div class="icon-carousel-item">📜</div>'
        '<div class="icon-carousel-item">🗺️</div>'
        '<div class="icon-carousel-item">🎶</div>'
        '</div></div>'
    )

hero_banner_html = (
    f'<div class="hero-banner">'
    f'{hero_media_html}'
    f'<div>'
    f'<div class="hero-title">East Galway Oral History &amp; Military Archives (1982)</div>'
    f'<div class="hero-subtitle">'
    f"Preserving the Spoken Memories, IRA History, Ballads &amp; Genealogy of <strong>Pat Mannion (b. 1893, age 88)</strong><br/>"
    f"Recorded on New Year's Day 1982 in Annaghmore West, Parish of Moylough, County Galway"
    f'</div>'
    f'<div class="hero-pills">'
    f'<span class="hero-pill">Moylough &amp; Mountbellew</span>'
    f'<span class="hero-pill">Military Archives Rolls RO/265, RO/267 &amp; RO/273</span>'
    f'<span class="hero-pill">1916–1923 Uniforms, Medals &amp; Arms</span>'
    f'<span class="hero-pill">Mannion Family Tree (1766–1982)</span>'
    f'</div></div></div>'
)
st.markdown(hero_banner_html, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# USER-FRIENDLY QUICK-START GUIDE & ARCHIVAL LINKS BAR
# ---------------------------------------------------------------------------
welcome_strip_html = (
    f'<div class="welcome-strip">'
    f'<strong>Archive Guide:</strong> '
    f'Press <strong>Play</strong> on the audio bar below to follow the <strong>live auto-scrolling transcript</strong> (or tap any line to jump straight to that moment). '
    f'Use the tabs or direct links below to explore the map, family tree, photo slideshow, or edit transcript lines.'
    f'<div class="link-grid">'
    f'<a class="ext-link-btn" href="{YOUTUBE_URL}" target="_blank">YouTube Original &#8599;</a><a class="ext-link-btn" href="{GDRIVE_AUDIO_VIEW_URL}" target="_blank">Google Drive Audio &#8599;</a>'
    f'<a class="ext-link-btn" href="https://www.militaryarchives.ie/en/online-collections/military-service-pensions-collection-1916-1923/brigade-activity-reports/operations/activity-in-moylough-galway" target="_blank">Moylough Activity &#8599;</a>'
    f'<a class="ext-link-btn" href="http://mspcsearch.militaryarchives.ie/docs/files//PDF_Membership/8/RO%2060%20-%20611/MA-MSPC-RO-265.pdf" target="_blank">Mountbellew Roll (RO/265) &#8599;</a>'
    f'<a class="ext-link-btn" href="http://mspcsearch.militaryarchives.ie/docs/files/PDF_Membership/8/MA-MSPC-RO-267.pdf" target="_blank">Ballygar Roll (RO/267) &#8599;</a>'
    f'<a class="ext-link-btn" href="http://www.census.nationalarchives.ie/" target="_blank">1901/1911 Census &#8599;</a>'
    f'</div></div>'
)
st.markdown(welcome_strip_html, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# PERSISTENT SYNCHRONIZED AUDIO PLAYER (LOCAL OR GOOGLE DRIVE REFERENCE)
# ---------------------------------------------------------------------------
if selected_audio_path == "GDRIVE_REMOTE":
    cached_drive_path = None
    if os.path.exists(GDRIVE_CACHED_AUDIO_FILE) and os.path.getsize(GDRIVE_CACHED_AUDIO_FILE) > 100_000:
        cached_drive_path = GDRIVE_CACHED_AUDIO_FILE
    else:
        with st.spinner("Fetching archive audio from Google Drive (cached locally after first load)..."):
            cached_drive_path = fetch_gdrive_audio_if_needed(GDRIVE_CACHED_AUDIO_FILE)

    if cached_drive_path and os.path.exists(cached_drive_path):
        st.audio(cached_drive_path, format="audio/mp3", start_time=st.session_state.audio_start_sec)
    else:
        st.info(
            f"Streaming directly via Google Drive reference ([Open in Google Drive ↗]({GDRIVE_AUDIO_VIEW_URL})). "
            "If browser playback is restricted by Drive quota, use the embedded preview below."
        )
        st.audio(GDRIVE_AUDIO_DIRECT_URL, format="audio/mp3", start_time=st.session_state.audio_start_sec)
        with st.expander("Open Google Drive Embedded Audio Player", expanded=False):
            components.iframe(GDRIVE_AUDIO_PREVIEW_URL, height=90)
elif selected_audio_path and os.path.exists(selected_audio_path):
    is_ref_clip = selected_audio_path == SINGING_REF_FILE
    start_sec = 0 if is_ref_clip else st.session_state.audio_start_sec
    st.audio(selected_audio_path, format=selected_audio_format, start_time=start_sec)
else:
    st.warning("Audio file not found locally. Switch to Google Drive Archive Audio in the sidebar.")

with st.expander("🎬 Open Embedded Video Player (Local MP4 or YouTube)", expanded=False):
    if video_source_mode.startswith("Local") and os.path.exists(LOCAL_VIDEO_FILE):
        st.video(LOCAL_VIDEO_FILE, start_time=st.session_state.audio_start_sec)
    else:
        st.video(YOUTUBE_URL, start_time=st.session_state.audio_start_sec)

# Working quick-jump links under audio & above transcript (same-page sections that are always mounted)
under_audio_links_html = (
    '<div class="link-grid" style="margin:0.25rem 0 0.75rem 0;">'
    '<a class="ext-link-btn" href="#live-synced-transcript">Live Transcript</a>'
    '<a class="ext-link-btn" href="#edit-transcript-section">Edit Transcript &amp; Context</a>'
    '<a class="ext-link-btn" href="#community-notes-section">Community Notes</a>'
    '</div>'
)
st.markdown(under_audio_links_html, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# TOP NAVIGATION TABS (ALL MAJOR ARCHIVE FEATURES)
# ---------------------------------------------------------------------------
tab_transcript, tab_map, tab_slides, tab_tree, tab_archives, tab_factcheck, tab_dialect = st.tabs(
    [
        "📜 Live Synced Transcript",
        "🗺️ Map & Timeline",
        "🖼️ Family Photo Slideshow",
        "🌳 Mannion Family Tree",
        "🎖️ Military Archives",
        "🔍 Historical Fact-Check",
        "🗣️ Dialect Key",
    ]
)

# ===========================================================================
# TAB 1: LIVE SYNCED AUTO-SCROLLING TRANSCRIPT + USER SUGGESTED FIXES
# ===========================================================================
with tab_transcript:
    st.markdown('<div id="live-synced-transcript"></div>', unsafe_allow_html=True)
    tx_hdr_col, tx_btn_col = st.columns([3.5, 1.1])
    with tx_hdr_col:
        st.subheader("Live Auto-Scrolling Oral History Transcript")
    with tx_btn_col:
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        if st.button("⏸ Pause / ▶ Play", key="top_tx_pause_play", **compat_stretch_kwarg()):
            components.html(
                "<script>(function(){try{const a=window.parent.document.querySelectorAll('audio');if(a&&a[0]){if(a[0].paused)a[0].play();else a[0].pause();}}catch(e){}})();</script>",
                height=0,
                width=0,
            )
    st.markdown(
        """
        <div class="context-banner">
            <strong>📚 Historical Background:</strong> Recorded on New Year's Day 1982 in Annaghmore West (Moylough, Co. Galway),
            88-year-old veteran <strong>Pat Mannion (b. 1893)</strong> recounts Easter Week 1916 mobilization from Athenry,
            North-East Galway IRA barracks raids in Mountbellew, the Moylough graveyard ambush, the 1921 Anglo-Irish Treaty split,
            and his family's 19th-century battering-ram eviction and emigration to Pittsburgh, Philadelphia, and New York.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Load any user-applied transcript fixes so they reflect live
    user_suggestions = load_transcript_suggestions()
    applied_fixes_map = {
        s["timestamp"]: s
        for s in user_suggestions
        if s.get("applied") and s.get("timestamp") and s.get("suggested_text")
    }

    if os.path.exists(COHERE_TRANSCRIPT_FILE):
        with st.expander("🧠 View Cohere AI Dialect-Refined Output (`cohere_transcript.json`)", expanded=False):
            with open(COHERE_TRANSCRIPT_FILE, "r", encoding="utf-8") as cf:
                cohere_chunks = json.load(cf)
            st.success(f"Loaded {len(cohere_chunks)} Cohere-transcribed segments.")
            for c_idx, ch in enumerate(cohere_chunks):
                c1, c2 = st.columns([0.2, 0.8])
                with c1:
                    if st.button(f"▶ {ch['timestamp']}", key=f"coh_{c_idx}", **compat_stretch_kwarg()):
                        st.session_state.audio_start_sec = ch["seconds"]
                        st.rerun()
                with c2:
                    st.markdown(f"**[{ch['model']}]** {ch['text']}")

    with st.expander("📖 Chapter Overview & Quick Jump Guide", expanded=False):
        for ch_idx, (ch_title, ch_data) in enumerate(TRANSCRIPT_SECTIONS.items()):
            first_ts = ch_data["dialogue"][0][0]
            c_btn, c_txt = st.columns([0.2, 0.8])
            with c_btn:
                if st.button(f"▶ {first_ts}", key=f"ch_jump_{ch_idx}", **compat_stretch_kwarg()):
                    st.session_state.audio_start_sec = timestamp_to_seconds(first_ts)
                    st.rerun()
            with c_txt:
                st.markdown(f"**{ch_title}** (`{ch_data['era']}`) — *{ch_data['summary']}*")

    col_search, col_chapter, col_auto = st.columns([2.0, 1.3, 0.7])
    with col_search:
        search_query = st.text_input(
            "🔎 Search transcript (e.g., 'Mountbellew', 'Kelly', 'Ballygar', 'eviction', 'Pittsburgh'):",
            "",
        ).strip().lower()
    with col_chapter:
        selected_section = st.selectbox(
            "Filter by Chapter:",
            ["All Chapters (Full Transcript)"] + list(TRANSCRIPT_SECTIONS.keys()),
        )
    with col_auto:
        st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)
        auto_scroll_enabled = st.checkbox("Auto-scroll", value=True)

    flat_lines = []
    all_ts_options = []
    ts_lookup = {}

    for title, data in TRANSCRIPT_SECTIONS.items():
        for ts, spk, txt, ref in data["dialogue"]:
            # Apply any saved transcript edit if present
            if ts in applied_fixes_map:
                spk = applied_fixes_map[ts].get("speaker") or spk
                txt = applied_fixes_map[ts].get("suggested_text") or txt
                if "historical_note" in applied_fixes_map[ts]:
                    ref = applied_fixes_map[ts]["historical_note"]

            all_ts_options.append(f"{ts} — {spk}: {txt[:55]}...")
            ts_lookup[ts] = (spk, txt, ref)

            if selected_section != "All Chapters (Full Transcript)" and selected_section != title:
                continue
            if (
                not search_query
                or search_query in txt.lower()
                or search_query in spk.lower()
                or search_query in ref.lower()
            ):
                flat_lines.append(
                    {
                        "chapter": title,
                        "ts": ts,
                        "start": timestamp_to_seconds(ts),
                        "speaker": spk,
                        "text": txt,
                        "ref": ref,
                    }
                )

    for i, item in enumerate(flat_lines):
        if i + 1 < len(flat_lines):
            item["end"] = max(item["start"] + 1, flat_lines[i + 1]["start"])
        else:
            item["end"] = 999999

    lines_json = json.dumps(flat_lines, ensure_ascii=False)
    auto_scroll_js = "true" if auto_scroll_enabled else "false"

    sync_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            margin: 0;
            padding: 0;
            background: transparent;
        }}
        #status-bar {{
            background: linear-gradient(90deg, #0B2E22 0%, #154734 100%);
            color: #FEF9C3;
            padding: 10px 14px;
            border-radius: 12px 12px 0 0;
            border-bottom: 2px solid #C59B27;
            font-size: 13px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
        }}
        .bar-actions {{
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
        }}
        .bar-btn {{
            background: rgba(255, 255, 255, 0.14);
            color: #FEF9C3;
            border: 1px solid #E6C258;
            border-radius: 6px;
            padding: 4px 10px;
            font-size: 12px;
            font-weight: 700;
            cursor: pointer;
            text-decoration: none;
            transition: background 0.15s ease;
        }}
        .bar-btn:hover {{
            background: #169B62;
            color: #FFFFFF;
        }}
        .line-edit-link {{
            float: right;
            font-size: 11.5px;
            color: #154734;
            background: #F4F3EE;
            border: 1px solid #C59B27;
            border-radius: 5px;
            padding: 1px 7px;
            text-decoration: none;
            font-weight: 600;
            margin-left: 8px;
        }}
        .line-edit-link:hover {{
            background: #154734;
            color: #FFFFFF;
        }}
        #transcript-box {{
            height: 520px;
            overflow-y: auto;
            border: 1px solid #DCD9CE;
            border-top: none;
            border-radius: 0 0 12px 12px;
            background: #FFFFFF;
            padding: 12px 14px;
            scroll-behavior: smooth;
        }}
        .chapter-divider {{
            background: #F4F3EE;
            color: #113829;
            font-family: Georgia, serif;
            font-weight: 700;
            font-size: 13.5px;
            padding: 8px 12px;
            border-radius: 8px;
            margin: 14px 0 8px 0;
            border-left: 5px solid #C59B27;
        }}
        .line-row {{
            padding: 10px 12px;
            border-radius: 8px;
            margin-bottom: 7px;
            border-left: 4px solid transparent;
            cursor: pointer;
            transition: background-color 0.2s ease, border-color 0.2s ease;
            line-height: 1.55;
            font-size: 14.5px;
            color: #1C2522;
            word-wrap: break-word;
        }}
        .line-row:hover {{
            background-color: #F7F6F0;
        }}
        .line-row.active {{
            background-color: #ECFDF5;
            border-left: 4px solid #169B62;
            box-shadow: 0 2px 6px rgba(22, 155, 98, 0.14);
        }}
        .ts-pill {{
            font-family: monospace;
            font-size: 12px;
            background: #EAE8DF;
            color: #1C2522;
            padding: 3px 7px;
            border-radius: 5px;
            margin-right: 7px;
            font-weight: 600;
            display: inline-block;
        }}
        .line-row.active .ts-pill {{
            background: #169B62;
            color: #FFFFFF;
        }}
        .spk-pat {{
            font-weight: 700;
            color: #113829;
        }}
        .spk-other {{
            font-weight: 700;
            color: #1D4ED8;
        }}
        .hist-note {{
            display: inline-block;
            margin-top: 5px;
            background: #FFFDF5;
            border: 1px solid #F3E3B2;
            color: #78350F;
            font-size: 12px;
            padding: 3px 8px;
            border-radius: 6px;
        }}
        @media (max-width: 600px) {{
            #transcript-box {{
                height: 430px;
                padding: 10px;
            }}
            .line-row {{
                font-size: 13.8px;
                padding: 9px 10px;
            }}
        }}
    </style>
    </head>
    <body>
        <div id="status-bar">
            <span>☘️ <strong>Live Synchronized Transcript</strong> (Tap any line to seek)</span>
            <div class="bar-actions">
                <button id="play-pause-btn" class="bar-btn" type="button">⏸ Pause</button>
                <a id="jump-edit-btn" class="bar-btn" href="#edit-transcript-section" target="_parent">✏️ Edit Transcript &amp; Context</a>
                <span id="live-clock">Audio Time: 00:00:00</span>
            </div>
        </div>
        <div id="transcript-box"></div>

        <script>
            const lines = {lines_json};
            const autoScroll = {auto_scroll_js};
            const box = document.getElementById("transcript-box");
            const clock = document.getElementById("live-clock");
            const playPauseBtn = document.getElementById("play-pause-btn");
            const jumpEditBtn = document.getElementById("jump-edit-btn");

            function scrollToParentEditor(e) {{
                try {{
                    const targetEl = window.parent.document.getElementById("edit-transcript-section");
                    if (targetEl) {{
                        e.preventDefault();
                        targetEl.scrollIntoView({{ behavior: "smooth", block: "start" }});
                    }}
                }} catch (err) {{}}
            }}

            if (jumpEditBtn) {{
                jumpEditBtn.addEventListener("click", scrollToParentEditor);
            }}

            if (playPauseBtn) {{
                playPauseBtn.addEventListener("click", () => {{
                    const audioEl = getParentAudio();
                    if (!audioEl) return;
                    if (audioEl.paused) {{
                        audioEl.play();
                        playPauseBtn.textContent = "⏸ Pause";
                    }} else {{
                        audioEl.pause();
                        playPauseBtn.textContent = "▶ Play";
                    }}
                }});
            }}

            let lastChapter = "";
            lines.forEach((item, idx) => {{
                if (item.chapter !== lastChapter) {{
                    const chDiv = document.createElement("div");
                    chDiv.className = "chapter-divider";
                    chDiv.textContent = item.chapter;
                    box.appendChild(chDiv);
                    lastChapter = item.chapter;
                }}

                const row = document.createElement("div");
                row.className = "line-row";
                row.id = "line-" + idx;
                row.dataset.start = item.start;
                row.dataset.end = item.end;

                const spkClass = item.speaker.includes("Pat Mannion") ? "spk-pat" : "spk-other";
                const refHtml = item.ref ? `<br/><span class="hist-note">📚 ${{item.ref}}</span>` : "";

                row.innerHTML = `<a class="line-edit-link" href="?edit_ts=${{encodeURIComponent(item.ts)}}#edit-transcript-section" target="_parent" title="Edit this line or historical context">Edit Context</a><span class="ts-pill">▶ ${{item.ts}}</span><span class="${{spkClass}}">${{item.speaker}}:</span> ${{item.text}}${{refHtml}}`;

                const editLink = row.querySelector(".line-edit-link");
                if (editLink) {{
                    editLink.addEventListener("click", (e) => {{
                        e.stopPropagation();
                        e.preventDefault();
                        try {{
                            const baseUrl = window.parent.location.href.split("?")[0].split("#")[0];
                            window.parent.location.href = `${{baseUrl}}?edit_ts=${{encodeURIComponent(item.ts)}}#edit-transcript-section`;
                        }} catch (err) {{
                            scrollToParentEditor(e);
                        }}
                    }});
                }}

                row.addEventListener("click", () => {{
                    const audioEl = getParentAudio();
                    if (audioEl) {{
                        audioEl.currentTime = item.start;
                        audioEl.play();
                        if (playPauseBtn) playPauseBtn.textContent = "⏸ Pause";
                    }}
                }});

                box.appendChild(row);
            }});

            function getParentAudio() {{
                try {{
                    const parentAudios = window.parent.document.querySelectorAll("audio");
                    if (parentAudios && parentAudios.length > 0) return parentAudios[0];
                }} catch (e) {{}}
                try {{
                    const localAudios = document.querySelectorAll("audio");
                    return localAudios.length > 0 ? localAudios[0] : None;
                }} catch (e) {{
                    return null;
                }}
            }}

            function formatTime(sec) {{
                const s = Math.floor(sec);
                const h = Math.floor(s / 3600);
                const m = Math.floor((s % 3600) / 60);
                const r = s % 60;
                return [h, m, r].map(v => String(v).padStart(2, "0")).join(":");
            }}

            let activeIdx = -1;

            setInterval(() => {{
                const audioEl = getParentAudio();
                if (!audioEl) return;

                if (playPauseBtn) {{
                    playPauseBtn.textContent = audioEl.paused ? "▶ Play" : "⏸ Pause";
                }}

                const t = audioEl.currentTime;
                clock.textContent = "Audio Time: " + formatTime(t);

                let foundIdx = -1;
                for (let i = 0; i < lines.length; i++) {{
                    if (t >= lines[i].start && t < lines[i].end) {{
                        foundIdx = i;
                        break;
                    }}
                }}

                if (foundIdx !== -1 && foundIdx !== activeIdx) {{
                    if (activeIdx !== -1) {{
                        const prevEl = document.getElementById("line-" + activeIdx);
                        if (prevEl) prevEl.classList.remove("active");
                    }}
                    const currEl = document.getElementById("line-" + foundIdx);
                    if (currEl) {{
                        currEl.classList.add("active");
                        if (autoScroll) {{
                            currEl.scrollIntoView({{ behavior: "smooth", block: "center" }});
                        }}
                    }}
                    activeIdx = foundIdx;
                }}
            }}, 300);
        </script>
    </body>
    </html>
    """
    components.html(sync_html, height=590, scrolling=False)

    # --- DIRECT TRANSCRIPT TEXT EDITOR & COMMUNITY CORRECTIONS ---
    st.markdown("---")
    st.markdown('<div id="edit-transcript-section"></div>', unsafe_allow_html=True)
    with st.expander("✏️ Edit Transcript Text & Historical Context (Live Update)", expanded=True):
        st.markdown(
            "Select any timestamped line below to listen to that exact audio clip, edit the speaker, transcript text, "
            "or historical note, and save your correction directly to `transcript_suggestions.json`."
        )
        # Resolve pre-selected timestamp from query param (?edit_ts=HH:MM:SS) if user clicked 'Edit Context' on a row
        qp_edit_ts = ""
        try:
            qp_val = st.query_params.get("edit_ts", "")
            qp_edit_ts = qp_val[0] if isinstance(qp_val, list) else str(qp_val or "")
        except Exception:
            try:
                qp_dict = st.experimental_get_query_params()
                qp_edit_ts = (qp_dict.get("edit_ts") or [""])[0]
            except Exception:
                qp_edit_ts = ""

        default_edit_idx = 0
        if qp_edit_ts:
            for opt_i, opt_str in enumerate(all_ts_options):
                if opt_str.startswith(qp_edit_ts + " —"):
                    default_edit_idx = opt_i
                    break

        sug_col1, sug_col2 = st.columns([1.25, 1.0])
        with sug_col1:
            chosen_ts_label = st.selectbox(
                "1. Select Line to Edit (by Timestamp):",
                all_ts_options,
                index=default_edit_idx,
            )
            chosen_ts = chosen_ts_label.split(" — ")[0].strip()
            curr_spk, curr_txt, curr_ref = ts_lookup.get(chosen_ts, ("Pat Mannion", "", ""))

            if qp_edit_ts and qp_edit_ts == chosen_ts:
                st.info(f"Editing passage at **[{chosen_ts}]** ({curr_spk})")
                components.html(
                    "<script>(function(){try{setTimeout(()=>{const el=window.parent.document.getElementById('edit-transcript-section');if(el)el.scrollIntoView({behavior:'smooth',block:'start'});},250);}catch(e){}})();</script>",
                    height=0,
                    width=0,
                )

            if st.button(f"🔊 Play Audio at [{chosen_ts}] to Verify Wording", key="play_edit_line_btn", **compat_stretch_kwarg()):
                st.session_state.audio_start_sec = timestamp_to_seconds(chosen_ts)
                st.rerun()

            with st.form("suggest_transcript_fix_form"):
                edit_speaker = st.text_input("Speaker Name:", value=curr_spk)
                edit_text = st.text_area("Edit Transcript Text:", value=curr_txt, height=115)
                edit_note = st.text_input(
                    "Historical Reference / Surname Note:",
                    value=curr_ref,
                    placeholder="Optional historical reference or local spelling note",
                )
                contributor_name = st.text_input("Edited By (optional):", placeholder="e.g., Aodhan / Family Member")
                apply_now = st.checkbox("Apply edit immediately to live transcript", value=True)
                if st.form_submit_button("💾 Save Transcript Edit", **compat_stretch_kwarg()):
                    if edit_text.strip():
                        save_transcript_suggestion(
                            timestamp_str=chosen_ts,
                            speaker_name=edit_speaker,
                            original_line=curr_txt,
                            suggested_text=edit_text,
                            historical_note=edit_note,
                            submitted_by=contributor_name,
                            apply_immediately=apply_now,
                        )
                        try:
                            if "edit_ts" in st.query_params:
                                del st.query_params["edit_ts"]
                        except Exception:
                            pass
                        st.success(f"Saved transcript edit for [{chosen_ts}]!")
                        st.rerun()
                    else:
                        st.warning("Transcript text cannot be empty.")

        with sug_col2:
            st.markdown(f"**Saved Transcript Edits ({len(user_suggestions)})**")
            if not user_suggestions:
                st.info("No edits saved yet. Any line you edit on the left will update the live transcript immediately and appear here.")
            else:
                for s_idx, s_item in enumerate(user_suggestions[:10]):
                    status_tag = "Active" if s_item.get("applied") else "Pending"
                    st.markdown(
                        f'<div class="comment-card">'
                        f'<div style="display:flex;justify-content:space-between;margin-bottom:4px;">'
                        f'<strong>[{s_item["timestamp"]}] {s_item["speaker"]} ({status_tag})</strong>'
                        f'<span style="font-size:0.78rem;color:#64748B;">{s_item["submitted_at"]}</span>'
                        f'</div>'
                        f'<div style="font-size:0.86rem;color:#113829;margin-bottom:4px;"><strong>Updated:</strong> {s_item["suggested_text"]}</div>'
                        f'<div style="font-size:0.78rem;color:#64748B;">Edited by {s_item["submitted_by"]}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                export_json_str = json.dumps(user_suggestions, indent=2, ensure_ascii=False)
                st.download_button(
                    "Download Saved Transcript Edits (JSON)",
                    data=export_json_str,
                    file_name="transcript_suggestions.json",
                    mime="application/json",
                    **compat_stretch_kwarg(),
                )

    with st.expander("🔗 Archival Context & Mannion Family Tree References", expanded=True):
        ctx_source_text = search_query if search_query else f"{selected_section} Mountbellew Moylough Ballygar Tuam Higgins Volunteers"
        if render_keyword_context is not None:
            matched_cnt = render_keyword_context(ctx_source_text)
            if matched_cnt == 0 and search_query:
                st.caption("No keyword context match for that filter—showing general East Galway archival sources.")
                render_keyword_context("Mountbellew Moylough Ballygar Volunteers")
        if render_family_tree is not None:
            st.markdown("---")
            st.markdown('<div id="mannion-family-tree-section"></div>', unsafe_allow_html=True)
            st.markdown("#### Mannion Family & Genealogy Tree")
            render_family_tree("tab1_tree")

# ===========================================================================
# TAB 2: HORIZONTAL SCROLLING TIMELINE, MAP & ERA-ACCURATE ARTIFACTS
# ===========================================================================
with tab_map:
    st.markdown('<div id="map-and-timeline-section"></div>', unsafe_allow_html=True)
    st.subheader("Interactive Scrolling Timeline & East Galway Map (1829–1923)")
    st.markdown(
        """
        <div class="context-banner">
            <strong>🗺️ East Galway Revolutionary &amp; Land War Geography:</strong> Scroll horizontally across the timeline
            cards below or use the slider/buttons to step through 1829–1923. Each stop focuses the map on the exact
            County Galway townland, cues Pat Mannion's recorded testimony, and displays era-appropriate locations, uniforms,
            service medals, and weapons.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Render a sleek horizontal scrolling timeline strip (HTML/CSS) showing all 7 milestones
    st.session_state.selected_event_idx = max(0, min(len(TIMELINE_EVENTS) - 1, int(st.session_state.selected_event_idx)))
    active_ev_idx = st.session_state.selected_event_idx
    timeline_cards_html = []
    for idx, ev in enumerate(TIMELINE_EVENTS):
        is_curr = idx == active_ev_idx
        border_col = "#169B62" if is_curr else "#C59B27"
        bg_col = "#ECFDF5" if is_curr else "#FFFFFF"
        badge_bg = "#169B62" if is_curr else "#154734"
        active_tag = " • ACTIVE" if is_curr else ""
        timeline_cards_html.append(
            f'<div style="min-width:235px; max-width:235px; scroll-snap-align:start; background:{bg_col}; '
            f'border:2px solid {border_col}; border-radius:12px; padding:11px 13px; flex-shrink:0; '
            f'box-shadow:0 3px 8px rgba(0,0,0,0.06);">'
            f'<div style="display:inline-block; background:{badge_bg}; color:#FEF9C3; font-size:11px; '
            f'font-weight:700; padding:2px 8px; border-radius:999px; margin-bottom:5px;">{ev["year"]}{active_tag}</div>'
            f'<div style="font-family:Georgia,serif; font-weight:700; font-size:13.5px; color:#113829; '
            f'line-height:1.3; margin-bottom:4px;">{ev["title"]}</div>'
            f'<div style="font-size:11.8px; color:#475569;">📍 {ev["place"]}</div>'
            f'</div>'
        )

    st.markdown(
        f"""
        <div style="display:flex; overflow-x:auto; gap:12px; padding:8px 4px 14px 4px;
                    scroll-snap-type:x mandatory; scrollbar-width:thin; margin-bottom:8px;">
            {''.join(timeline_cards_html)}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Interactive Timeline Scrubber + Prev/Next Controls synced to Map
    event_labels = [f"{ev['year']} — {ev['title']}" for ev in TIMELINE_EVENTS]
    sc_prev, sc_slider, sc_next = st.columns([0.85, 3.3, 0.85])
    with sc_prev:
        st.markdown("<div style='height:24px;'></div>", unsafe_allow_html=True)
        if st.button("⬅️ Earlier", key="ev_prev", **compat_stretch_kwarg()):
            st.session_state.selected_event_idx = (st.session_state.selected_event_idx - 1) % len(TIMELINE_EVENTS)
            st.rerun()
    with sc_slider:
        chosen_ev_label = st.select_slider(
            "🎞️ Scrub Chronological Timeline (1829 – 1923):",
            options=event_labels,
            value=event_labels[st.session_state.selected_event_idx],
        )
        new_idx = event_labels.index(chosen_ev_label)
        if new_idx != st.session_state.selected_event_idx:
            st.session_state.selected_event_idx = new_idx
            st.rerun()
    with sc_next:
        st.markdown("<div style='height:24px;'></div>", unsafe_allow_html=True)
        if st.button("Later ➡️", key="ev_next", **compat_stretch_kwarg()):
            st.session_state.selected_event_idx = (st.session_state.selected_event_idx + 1) % len(TIMELINE_EVENTS)
            st.rerun()

    selected_event = TIMELINE_EVENTS[st.session_state.selected_event_idx]

    st.markdown("---")

    # Clean 2-column layout: Left = Synced Map + Audio Cue, Right = Historical Narrative & Primary Source
    col_map, col_detail = st.columns([1.0, 1.15])

    with col_map:
        st.markdown(f"#### 📍 {selected_event['place']}")
        map_mode = st.radio(
            "Map Zoom:",
            ["Focus on Selected Site", "Overview of All 7 Sites"],
            horizontal=True,
        )

        if map_mode == "Focus on Selected Site":
            focus_df = pd.DataFrame([{"lat": selected_event["lat"], "lon": selected_event["lon"]}])
            st.map(focus_df, zoom=12, height=340)
        else:
            all_sites_df = pd.DataFrame(
                [{"lat": e["lat"], "lon": e["lon"]} for e in TIMELINE_EVENTS]
            )
            st.map(all_sites_df, zoom=9, height=340)

        if st.button(
            f"🔊 Listen to Pat Mannion's Account ({seconds_to_timestamp(selected_event['audio_sec'])})",
            key="cue_ev_audio",
            **compat_stretch_kwarg(),
        ):
            st.session_state.audio_start_sec = selected_event["audio_sec"]
            st.rerun()

    with col_detail:
        st.markdown(
            f"""
            <div class="timeline-detail-card">
                <span class="timestamp-badge">{selected_event['year']}</span>
                <span class="timestamp-badge">{selected_event['transcript_ref']}</span>
                <h3 style="margin-top:0.55rem; color:#113829;">{selected_event['title']}</h3>
                <p><strong>📍 Location:</strong> {selected_event['place']}</p>
                <p><strong>🎙️ Pat Mannion's Words:</strong> <em>"{selected_event['quote']}"</em></p>
                <p><strong>📚 Historical Context:</strong> {selected_event['context']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander(f"🎖️ Primary Source Record: {selected_event['archive_ref_title']}", expanded=True):
            st.markdown(selected_event["archive_ref_text"])
            st.markdown(f"[🔗 Open Primary Source Record ↗]({selected_event['archive_ref_url']})")

        if render_keyword_context is not None:
            ev_blob = f"{selected_event['title']} {selected_event['place']} {selected_event['context']} {selected_event['quote']}"
            render_keyword_context(ev_blob)

    # Era-Accurate Period Location, Uniform, Medal & Weapon Gallery
    st.markdown(f"#### 🖼️ Era-Accurate Gallery ({selected_event['year']})")
    gallery_items = selected_event["gallery"]
    g_cols = st.columns(len(gallery_items))
    for g_idx, (default_cat, commons_file, default_label, default_visual) in enumerate(gallery_items):
        img_key = f"timeline_{selected_event['id']}_{g_idx}"
        saved_meta = USER_IMAGE_ANNOTATIONS.get(img_key, {})
        disp_cat = saved_meta.get("category") or default_cat
        disp_label = saved_meta.get("title") or default_label
        disp_visual = saved_meta.get("visual_details") or default_visual
        custom_url = saved_meta.get("custom_image_url", "")

        with g_cols[g_idx]:
            resolved_img = fetch_or_cache_wikimedia_image(
                commons_file,
                fallback_svg_title=disp_label,
                custom_override=custom_url,
                category=disp_cat,
            )
            st.image(resolved_img, **compat_stretch_kwarg())
            st.markdown(
                f'<div class="image-label-bar"><span class="artifact-badge">{disp_cat}</span>'
                f'<strong>{disp_label}</strong>'
                f'<span class="visual-inference-note">🖼️ {disp_visual}</span></div>',
                unsafe_allow_html=True,
            )
            with st.expander("✏️ Correct / Relabel Image", expanded=False):
                with st.form(f"edit_tl_img_{img_key}"):
                    new_cat = st.selectbox(
                        "Category:",
                        ["Location", "Uniform", "Medal", "Weapon", "Eviction", "Family"],
                        index=["Location", "Uniform", "Medal", "Weapon", "Eviction", "Family"].index(disp_cat)
                        if disp_cat in ["Location", "Uniform", "Medal", "Weapon", "Eviction", "Family"]
                        else 0,
                    )
                    new_lbl = st.text_input("Image Title / Label:", value=disp_label)
                    new_vis = st.text_area("Brief Description of Contents:", value=disp_visual, height=75)
                    uploaded_img = st.file_uploader(
                        "Upload Replacement Photo (JPG/PNG):",
                        type=["jpg", "jpeg", "png", "webp"],
                        key=f"up_tl_{img_key}",
                    )
                    new_src = st.text_input(
                        "Or Image URL / Local Path:",
                        value=custom_url,
                        placeholder="https://... or slides/frame_005.jpg",
                    )
                    if st.form_submit_button("Save Label & Image", width="stretch"):
                        final_src = new_src
                        if uploaded_img is not None:
                            save_up_path = os.path.join(REF_IMG_DIR, f"custom_{img_key}_{uploaded_img.name}")
                            with open(save_up_path, "wb") as uf:
                                uf.write(uploaded_img.getbuffer())
                            final_src = save_up_path
                        save_image_annotation(img_key, new_lbl, new_cat, new_vis, final_src)
                        st.success("Saved!")
                        st.rerun()

    with st.expander("📋 View Full Chronological Index of All 7 Mapped Sites", expanded=False):
        sites_summary_df = pd.DataFrame(
            [
                {
                    "Year": e["year"],
                    "Location": e["place"],
                    "Event": e["title"],
                    "Transcript Ref": e["transcript_ref"],
                }
                for e in TIMELINE_EVENTS
            ]
        )
        st.dataframe(sites_summary_df, width="stretch", hide_index=True)

    with st.expander("⚔️ Complete Period Uniforms, Medals & Weapons Reference Showcase (1916–1923)", expanded=False):
        st.markdown(
            "Period uniforms, service medals, and firearms referenced across Pat Mannion's 1916–1923 account:"
        )
        showcase_items = [
            (
                "Medal (1916)",
                "1916_Medal.jpg",
                "1916 Rising Service Medal (Easter Week)",
                "Bronze sunburst medal depicting Cúchulainn at the GPO, suspended from a green-and-orange poplin ribbon.",
            ),
            (
                "Medal (1917–21)",
                "Irish_War_of_Independence_Service_Medal.jpg",
                "War of Independence Service Medal (1917–1921)",
                "Circular bronze 'Cogadh na Saoirse' medal featuring an armed Volunteer and 'Comhrac' combat bar on a black-and-tan ribbon.",
            ),
            (
                "Uniform (1916–21)",
                "Irish_Volunteers_marching_in_Dublin,_1916.jpg",
                "Irish Volunteers in Green Tunics & Puttees/Leggings",
                "Volunteers wearing dark-green wool service tunics, slouch hats, and wrapped puttees/leggings as seen at the 1920 Ballygar convention.",
            ),
            (
                "Uniform (1920–21)",
                "Michael_Collins_and_Arthur_Griffith.jpg",
                "Irish Volunteer / IRA Officer Uniform",
                "Tailored green wool tunic with standing collar, brass buttons, and Sam Browne leather cross-belt.",
            ),
            (
                "Uniform (1920)",
                "Black_and_Tans_in_Dublin,_1921.jpg",
                "Black and Tans & RIC Patrol in Crossley Tender",
                "Crown forces wearing dark RIC peaked caps paired with khaki British Army tunics aboard an open Crossley tender lorry.",
            ),
            (
                "Uniform (1922)",
                "Irish_Civil_War_National_Army_troops.jpg",
                "Free State National Army Soldiers (1922)",
                "Pro-Treaty National Army soldiers in green-khaki wool tunics and peaked caps following the handover of former RIC barracks.",
            ),
            (
                "Weapon (1916)",
                "Side-by-side_double-barreled_shotgun.jpg",
                "Side-by-Side Double-Barreled Shotgun",
                "12-bore break-action sporting shotgun; Pat Mannion was issued one with just two cartridges during the Mountbellew raid.",
            ),
            (
                "Weapon (1920–21)",
                "Lee-Enfield_No._1_Mk_III.jpg",
                "SMLE .303 Lee-Enfield Bolt-Action Rifle",
                "10-round magazine service rifle loaded by the RIC garrison inside Mountbellew Barracks—the bolt rattle Pat heard at the window.",
            ),
            (
                "Weapon (1920–21)",
                "Webley_Mk_VI_.455_Revolver.jpg",
                ".455 Webley Mk VI RIC Service Revolver",
                "Six-shot top-break service revolver carried by RIC constables and Black and Tans in Mountbellew.",
            ),
            (
                "Weapon (1920–23)",
                "Vickers_machine_gun_crew_1917.jpg",
                "Vickers .303 Heavy Machine Gun",
                "Tripod-mounted water-cooled .303 belt-fed machine gun fired from upper barracks windows down Mountbellew main street.",
            ),
        ]
        for row_start in range(0, len(showcase_items), 3):
            s_cols = st.columns(3)
            for offset in range(3):
                idx = row_start + offset
                if idx < len(showcase_items):
                    def_cat, c_file, def_lbl, def_vis = showcase_items[idx]
                    s_key = f"showcase_{idx}"
                    s_saved = USER_IMAGE_ANNOTATIONS.get(s_key, {})
                    s_cat = s_saved.get("category") or def_cat
                    s_lbl = s_saved.get("title") or def_lbl
                    s_vis = s_saved.get("visual_details") or def_vis
                    s_url = s_saved.get("custom_image_url", "")

                    with s_cols[offset]:
                        st.image(
                            fetch_or_cache_wikimedia_image(c_file, s_lbl, custom_override=s_url, category=s_cat),
                            width="stretch",
                        )
                        st.markdown(
                            f'<div class="image-label-bar" style="font-size:0.81rem;">'
                            f'<span class="artifact-badge">{s_cat}</span><strong>{s_lbl}</strong>'
                            f'<span class="visual-inference-note">🖼️ {s_vis}</span></div>',
                            unsafe_allow_html=True,
                        )
                        with st.expander("✏️ Edit", expanded=False):
                            with st.form(f"edit_sc_{s_key}"):
                                sc_cat = st.selectbox(
                                    "Type:",
                                    ["Medal (1916)", "Medal (1917–21)", "Uniform (1916–21)", "Uniform (1920–21)", "Uniform (1920)", "Uniform (1922)", "Weapon (1916)", "Weapon (1920–21)", "Weapon (1920–23)", "Location"],
                                    index=0,
                                )
                                sc_lbl = st.text_input("Label:", value=s_lbl)
                                sc_vis = st.text_area("Brief Description:", value=s_vis, height=65)
                                sc_up = st.file_uploader(
                                    "Upload Photo:",
                                    type=["jpg", "jpeg", "png", "webp"],
                                    key=f"up_sc_{s_key}",
                                )
                                sc_src = st.text_input("Or URL/Path:", value=s_url)
                                if st.form_submit_button("Save", width="stretch"):
                                    final_sc_src = sc_src
                                    if sc_up is not None:
                                        sc_path = os.path.join(REF_IMG_DIR, f"custom_{s_key}_{sc_up.name}")
                                        with open(sc_path, "wb") as uf:
                                            uf.write(sc_up.getbuffer())
                                        final_sc_src = sc_path
                                    save_image_annotation(s_key, sc_lbl, sc_cat, sc_vis, final_sc_src)
                                    st.rerun()

# ===========================================================================
# TAB 3: EXTRACTED PHOTO SLIDESHOW & GENERAL DESCRIPTIONS
# ===========================================================================
with tab_slides:
    st.markdown('<div id="family-slideshow-section"></div>', unsafe_allow_html=True)
    st.subheader("Archival Family Photo Slideshow (`./slides/`)")
    st.markdown(
        """
        <div class="context-banner">
            <strong>🖼️ About This Photo Collection:</strong> These archival slides were captured alongside the
            New Year's Day 1982 family recording in Annaghmore West, Moylough. They document three interlocking strands
            of East Galway heritage: (1) <strong>1916–1923 Irish Revolutionary history</strong> around Mountbellew, Moylough,
            and Ballygar; (2) <strong>19th- and 20th-century rural homestead life</strong> in Annaghmore (<em>Sliabh</em>); and
            (3) <strong>Mannion and Higgins family portraits</strong> spanning County Galway, England, Pittsburgh,
            Philadelphia, and New York. <strong>Slide #23</strong> serves as the featured emblem for this archive.
        </div>
        """,
        unsafe_allow_html=True,
    )

    if LOCAL_SLIDES:
        slides = []
        total_local = len(LOCAL_SLIDES)
        for idx, path in enumerate(LOCAL_SLIDES):
            fname = os.path.basename(path)
            s_key = f"slide_{fname}"
            saved = USER_IMAGE_ANNOTATIONS.get(s_key, {})
            def_cat, def_title, def_vis = infer_slide_visual_summary(idx, total_local, fname)
            slides.append(
                {
                    "key": s_key,
                    "filename": fname,
                    "image": path,
                    "title": f"Slide #{idx + 1} of {total_local}" + (" ⭐ (Featured Archive Thumbnail)" if idx == 22 else ""),
                    "category": saved.get("category") or def_cat,
                    "short_label": saved.get("title") or def_title,
                    "visual_details": saved.get("visual_details") or def_vis,
                    "is_edited": bool(saved),
                }
            )
    else:
        st.info(f"No extracted frames found in `{SLIDES_DIR}`. Displaying period archival reference cards.")
        slides = [
            {
                "key": f"fallback_slide_{i}",
                "filename": ev["gallery"][0][1],
                "image": fetch_or_cache_wikimedia_image(
                    ev["gallery"][0][1], ev["gallery"][0][2], category=ev["gallery"][0][0]
                ),
                "title": f"{ev['year']} — {ev['title']}",
                "category": ev["gallery"][0][0],
                "short_label": ev["gallery"][0][2],
                "visual_details": ev["gallery"][0][3],
                "is_edited": False,
            }
            for i, ev in enumerate(TIMELINE_EVENTS)
        ]

    total_slides = len(slides)
    if st.session_state.slide_idx >= total_slides:
        st.session_state.slide_idx = 0

    nav_prev, nav_slider, nav_next, nav_feat = st.columns([1, 3.2, 1, 1.1])
    with nav_prev:
        if st.button("⬅️ Previous", **compat_stretch_kwarg()):
            st.session_state.slide_idx = (st.session_state.slide_idx - 1) % total_slides
            st.rerun()
    with nav_slider:
        chosen_num = st.slider(
            "Jump to Slide:",
            min_value=1,
            max_value=total_slides,
            value=st.session_state.slide_idx + 1,
        )
        st.session_state.slide_idx = chosen_num - 1
    with nav_next:
        if st.button("Next ➡️", **compat_stretch_kwarg()):
            st.session_state.slide_idx = (st.session_state.slide_idx + 1) % total_slides
            st.rerun()
    with nav_feat:
        if total_slides >= 23:
            if st.button("⭐ Slide #23", width="stretch", help="Jump to featured thumbnail Slide #23"):
                st.session_state.slide_idx = 22
                st.rerun()

    current_slide = slides[st.session_state.slide_idx]

    slide_view_col, slide_edit_col = st.columns([1.45, 1.0])
    with slide_view_col:
        verified_tag = "✅ Verified Family Label" if current_slide["is_edited"] else "📋 General Archive Description"
        st.markdown(f"#### {current_slide['title']} (`{current_slide['filename']}`)")
        st.image(current_slide["image"], **compat_stretch_kwarg())
        st.markdown(
            f'<div class="image-label-bar"><span class="artifact-badge">{current_slide["category"]}</span>'
            f'<strong>{current_slide["short_label"]}</strong> &nbsp;({verified_tag})'
            f'<span class="visual-inference-note">{current_slide["visual_details"]}</span></div>',
            unsafe_allow_html=True,
        )

    with slide_edit_col:
        st.markdown("#### ✏️ Correct & Label This Slide")
        with st.form(f"slide_label_form_{current_slide['key']}"):
            cat_options = [
                "Featured Archive Portrait",
                "1916–1921 Era",
                "Folklore & Homestead",
                "Family & Genealogy",
                "1982 Recording",
                "Uniform / Medal / Weapon",
                "Location / Landmarks",
            ]
            curr_cat_idx = cat_options.index(current_slide["category"]) if current_slide["category"] in cat_options else 0
            edited_cat = st.selectbox("Category Tag:", cat_options, index=curr_cat_idx)
            edited_label = st.text_input("Slide Title / Caption:", value=current_slide["short_label"])
            edited_details = st.text_area(
                "People, Location & Historical Details:",
                value=current_slide["visual_details"],
                height=140,
            )
            if st.form_submit_button("💾 Save Slide Correction", width="stretch"):
                save_image_annotation(current_slide["key"], edited_label, edited_cat, edited_details)
                st.success(f"Saved label for {current_slide['filename']}!")
                st.rerun()

    st.markdown("---")
    with st.expander("🖼️ Full Gallery Thumbnail Grid (Tap Any Slide to Inspect)", expanded=True):
        cols_per_row = 3
        for row_start in range(0, total_slides, cols_per_row):
            row_cols = st.columns(cols_per_row)
            for offset in range(cols_per_row):
                idx = row_start + offset
                if idx < total_slides:
                    with row_cols[offset]:
                        st.image(slides[idx]["image"], **compat_stretch_kwarg())
                        badge_mark = "⭐" if idx == 22 else ("✅" if slides[idx]["is_edited"] else "🏷️")
                        st.markdown(
                            f'<div class="image-label-bar" style="font-size:0.8rem;">'
                            f'<strong>{badge_mark} #{idx + 1}:</strong> {slides[idx]["short_label"]}'
                            f'<span class="visual-inference-note">{slides[idx]["visual_details"][:115]}...</span></div>',
                            unsafe_allow_html=True,
                        )
                        if st.button(f"Open Slide #{idx + 1}", key=f"thumb_{idx}", **compat_stretch_kwarg()):
                            st.session_state.slide_idx = idx
                            st.rerun()

# ===========================================================================
# TAB 3B: MANNION FAMILY & GENEALOGY TREE (1766–1982)
# ===========================================================================
with tab_tree:
    st.markdown('<div id="mannion-family-tree-section"></div>', unsafe_allow_html=True)
    st.subheader("Mannion & Higgins Family Genealogy (c. 1766–1982)")
    st.markdown(
        "<div class='context-banner'>"
        "<strong>Genealogical Context:</strong> Traced by Pat Mannion (b. 1893) and nephew Paul Mannion on New Year's Day 1982 "
        "in Annaghmore West, Parish of Moylough—spanning the 1829 Ahascragh headstone of Thomas Mannion and Bridget Gavin, "
        "the battering-ram evictions in Annaghmore East, marriage to Margaret Higgins of Coolkeen (Kilkerrin), "
        "and siblings who emigrated to Pittsburgh, Philadelphia, New York, and England."
        "</div>",
        unsafe_allow_html=True,
    )
    if render_family_tree is not None:
        render_family_tree("dedicated_tab_tree")
    else:
        st.info("Family tree module (`family_tree.py`) not found in the archive folder.")

# ===========================================================================
# TAB 4: IRISH MILITARY ARCHIVES DOSSIERS + HISTORICAL CONTEXT
# ===========================================================================
with tab_archives:
    st.markdown('<div id="military-archives-section"></div>', unsafe_allow_html=True)
    st.subheader("Irish Military Archives (`militaryarchives.ie`) Primary Source Dossiers")
    st.markdown(
        """
        <div class="context-banner">
            <strong>🎖️ Historical Context — Brigade Structure in East Galway (1916–1923):</strong> Because Moylough,
            Mountbellew, Ballygar, and Ahascragh sit along the Galway–Roscommon border, local IRA companies were organized
            under the <strong>3rd (South Roscommon) Brigade, 2nd Western Division</strong> alongside neighboring North Galway
            (Tuam) units. The <strong>1st (Mountbellew) Battalion</strong> (64 all ranks) and <strong>2nd (Ballygar) Battalion</strong>
            (132 all ranks) conducted road trenching, disarmament of off-duty RIC/Black and Tans, and night attacks on fortified
            stone barracks despite severe shortages of service rifles and explosives.
        </div>
        """,
        unsafe_allow_html=True,
    )

    arch_search = st.text_input(
        "🔎 Filter Military Archives records by location, person, or reference code (e.g., 'Moylough', 'Clancy', 'Higgins', 'RO/265', 'Ballygar'):",
        "",
    ).strip().lower()

    expand_all_arch = st.checkbox("Expand all archival dossiers", value=True)

    for rec in MILITARY_ARCHIVES_RECORDS:
        blob = f"{rec['ref_code']} {rec['title']} {rec['locations']} {rec['people']} {rec['summary']} {rec['details']}".lower()
        if arch_search and arch_search not in blob:
            continue

        with st.expander(f"[{rec['ref_code']}] {rec['title']}", expanded=expand_all_arch):
            st.markdown(
                f"""
                <div class="archive-dossier-box">
                    <span class="ref-code-badge">{rec['ref_code']}</span>
                    <strong>Locations Referenced:</strong> {rec['locations']}<br/>
                    <strong>Key Personnel &amp; Officers:</strong> {rec['people']}
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.markdown(f"**Archival Summary:** {rec['summary']}")
            st.markdown(f"**Relevance to Pat Mannion's Recording:** {rec['details']}")
            st.markdown(f"[🔗 View Original Document on militaryarchives.ie ↗]({rec['url']})")

# ===========================================================================
# TAB 5: HISTORICAL FACT-CHECKING + BROADER CONTEXT
# ===========================================================================
with tab_factcheck:
    st.markdown('<div id="fact-check-section"></div>', unsafe_allow_html=True)
    st.subheader("Historical Fact-Checking & Primary-Source Cross-Reference")
    st.markdown(
        """
        <div class="context-banner">
            <strong>🔍 Oral History Methodology:</strong> Recorded 60 years after the events of 1916–1923, Pat Mannion's
            testimony shows remarkable precision when tested against contemporary Irish Military Archives rolls, Dáil Éireann
            Treaty debate records, the 1901/1911 Census of Ireland, and Griffith's Valuation. Even minor chronological
            compressions (such as grouping the 77 Civil War executions into a single memory) align with exact historical totals.
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns(3)
    col1.metric("Historical Claims Checked", len(FACT_CHECKS))
    col2.metric("Corroborated by Primary Sources", "8 / 8 (100%)")
    col3.metric("Military Archives Files Linked", "6 MSPC Records")

    st.markdown("---")

    for idx, item in enumerate(FACT_CHECKS):
        with st.expander(
            f"{item['Claim / Event in Transcript']} — {item['Verification Status']}",
            expanded=(idx < 4),
        ):
            oral_stmt = item.get("Speaker's Statement", "")
            st.markdown(f'**🎙️ Oral Account:** *"{oral_stmt}"*')
            st.markdown(f"**📚 Archival Verification:** {item['Historical Evidence & Primary Sources']}")
            st.markdown(
                f"**🏛️ Primary Source Reference:** `{item['Source Code']}` — "
                f"[View Source Record ↗]({item['Source URL']})"
            )

    if render_family_tree is not None:
        st.markdown("---")
        with st.expander("🌳 Genealogy Cross-Check: Mannion & Higgins Family Tree (1766–1982)", expanded=False):
            render_family_tree("tab5_tree")

# ===========================================================================
# TAB 6: EAST GALWAY DIALECT & PHONETIC KEY
# ===========================================================================
with tab_dialect:
    st.markdown('<div id="dialect-key-section"></div>', unsafe_allow_html=True)
    st.subheader("East Galway Dialect & Phonetic Restoration Key")
    st.markdown(
        """
        <div class="context-banner">
            <strong>🗣️ Linguistic Context — 19th-Century East Galway Hiberno-English:</strong> Born in 1893 in the
            parish of Moylough, Pat Mannion spoke a traditional North-East Galway variety of Hiberno-English shaped by
            Irish (Gaeilge) phonology—characterized by dentalised <em>t/d</em> stops in place of English <em>th</em>,
            unrounded short vowels, and Irish loanwords such as <em>on the gadh</em> (on a spree) and <em>sliabh</em> (bogland/upland).
        </div>
        """,
        unsafe_allow_html=True,
    )

    for raw_asr, corrected, note in DIALECT_GLOSSARY:
        st.markdown(
            f"""
            <div class="dialect-box">
                <strong>Phonetic / ASR Form:</strong> <code>{raw_asr}</code> &nbsp;➡️&nbsp; <strong>Restored:</strong> <strong>{corrected}</strong><br/>
                <small>{note}</small>
            </div>
            """,
            unsafe_allow_html=True,
        )

# ---------------------------------------------------------------------------
# PERSISTENT FOOTER: VISITOR FEEDBACK & FAMILY HISTORICAL NOTES
# ---------------------------------------------------------------------------
st.markdown("---")
st.markdown('<div id="community-notes-section"></div>', unsafe_allow_html=True)
st.subheader("Community Feedback & Family Historical Notes")
st.markdown(
    "Have a family connection to the Mannions of Annaghmore, a local Moylough/Mountbellew memory, "
    "or general feedback on the archive? Leave a note below."
)

fb_col_form, fb_col_list = st.columns([1.0, 1.35])

with fb_col_form:
    with st.form("feedback_form", clear_on_submit=True):
        visitor_name = st.text_input("Your Name:", placeholder="e.g., Mary Mannion")
        visitor_location = st.text_input("Location / Family Branch:", placeholder="e.g., Mountbellew / Pittsburgh")
        visitor_comment = st.text_area(
            "Comment or Family Note:",
            placeholder="Share feedback, family history, or local memories...",
            height=115,
        )
        submitted = st.form_submit_button("Post Feedback", width="stretch")
        if submitted:
            if visitor_comment.strip():
                save_comment(visitor_name, visitor_location, visitor_comment)
                st.success("Thank you! Your comment has been saved to the archive.")
                st.rerun()
            else:
                st.warning("Please enter a comment before submitting.")

with fb_col_list:
    comments = load_comments()
    st.markdown(f"**Recent Notes ({len(comments)})**")
    for c in comments:
        st.markdown(
            f"""
            <div class="comment-card">
                <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
                    <strong>{c['name']} <span style="color:#475569; font-weight:400;">({c['location']})</span></strong>
                    <span style="font-size:0.8rem; color:#64748B;">{c['timestamp']}</span>
                </div>
                <div style="color:#1E293B; font-size:0.93rem;">{c['comment']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
