"""Build the official corpus: corpus/episodes.json and corpus/meta.json from the RSS feed.

Run from the repo root:
    python tools/build_corpus.py --cutoff 2026-12-03
    python tools/build_corpus.py --cutoff 2026-12-03 --feed corpus/feed.xml   # no download

Episodes are parsed exactly as Lab 1's s1_discover.py parses them, so corpus/episodes.json
has the same format as every team's Lab 1 episodes.json. The corpus is every episode
published on or before the cutoff date, minus the duplicates listed in corpus/excluded.json.

The cutoff is one week before the gold-standard deadline. After that, never rebuild the corpus.
"""

import argparse
import datetime
import email.utils
import hashlib
import html
import json
import os
import re
import shutil
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = ROOT / "corpus"
FEED_URL = "https://rss.buzzsprout.com/1004689.rss"
PODCAST = "Tech Won't Save Us"
USER_AGENT = "chunk-and-rank-challenge"
TIMEOUT_SECONDS = 60
# Titles with these words may be re-releases of an episode already in the corpus.
DUPLICATE_WORDS = ("replay", "redux", "rerun", "encore", "preview")

NAMESPACES = {
    "itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd",
    "podcast": "https://podcastindex.org/namespace/1.0",
}


def main():
    """Download (or read) the feed, filter it to the corpus, and write the corpus files."""
    args = parse_args()
    feed_path = CORPUS_DIR / "feed.xml"
    if args.feed.startswith(("http://", "https://")):
        print(f"Downloading {args.feed}")
        try:
            size = download(args.feed, feed_path)
        except urllib.error.URLError as e:
            if "CERTIFICATE_VERIFY_FAILED" in str(e):
                raise SystemExit(
                    "Python can't verify the feed's HTTPS certificate. On a Mac with Python from python.org,\n"
                    "run 'Install Certificates.command' in /Applications/Python 3.x, or download the feed yourself:\n"
                    f"  curl -L -o corpus/feed.xml {args.feed}\n"
                    "  python tools/build_corpus.py --cutoff ... --feed corpus/feed.xml")
            raise
        print(f"  saved {size:,} bytes to {feed_path.relative_to(ROOT)}")
    else:
        source = Path(args.feed)
        if source.resolve() != feed_path.resolve():
            shutil.copyfile(source, feed_path)
        print(f"Reading {source}")

    channel = ET.parse(feed_path).getroot().find("channel")
    episodes = parse_episodes(channel)
    excluded = load_json(CORPUS_DIR / "excluded.json", default=[])
    excluded_guids = {e["guid"] for e in excluded}
    check_excluded(excluded, {e["guid"] for e in episodes})

    in_range = [e for e in episodes if e["date"] <= args.cutoff]
    corpus = [e for e in in_range if e["guid"] not in excluded_guids]
    warn_possible_duplicates(corpus)

    write_json(corpus, CORPUS_DIR / "episodes.json")
    hours = sum(e["duration_seconds"] or 0 for e in corpus) / 3600
    write_json({
        "podcast": PODCAST,
        "feed_url": args.feed if args.feed.startswith("http") else FEED_URL,
        "cutoff_date": args.cutoff,
        "built_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "episodes": len(corpus),
        "excluded": len(in_range) - len(corpus),
        "hours": round(hours, 1),
    }, CORPUS_DIR / "meta.json")

    print(f"Feed: {len(episodes)} episodes; {len(in_range)} on or before {args.cutoff}.")
    print(f"Corpus: {len(corpus)} episodes ({len(in_range) - len(corpus)} excluded), {hours:.1f} hours, "
          f"{sum(1 for e in corpus if not e['vtt_url'])} without a VTT transcript.")
    print("Wrote corpus/episodes.json and corpus/meta.json")


def parse_args():
    """Read the command-line options."""
    parser = argparse.ArgumentParser(description="Build corpus/episodes.json from the podcast's RSS feed.")
    parser.add_argument("--cutoff", required=True, type=check_date,
                        help="last publication date to include, YYYY-MM-DD")
    parser.add_argument("--feed", default=FEED_URL, help="feed URL, or a path to a saved feed.xml")
    return parser.parse_args()


def check_date(text):
    """Accept only YYYY-MM-DD dates, so string comparison with episode dates works."""
    datetime.date.fromisoformat(text)
    if len(text) != 10:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD")
    return text


def check_excluded(excluded, feed_guids):
    """Warn about excluded.json entries that don't match the feed."""
    for entry in excluded:
        for key in ("guid", "duplicate_of"):
            if entry.get(key) and entry[key] not in feed_guids:
                print(f"  WARNING: excluded.json {key} {entry[key]} ({entry['title']}) is not in the feed")


def warn_possible_duplicates(corpus):
    """Flag new episodes whose titles suggest a re-release, so a human can check them."""
    previous = load_json(CORPUS_DIR / "episodes.json", default=[])
    if not previous:
        return
    old_guids = {e["guid"] for e in previous}
    for episode in corpus:
        title = episode["title"].lower()
        if episode["guid"] not in old_guids and any(word in title for word in DUPLICATE_WORDS):
            print(f"  CHECK: new episode may be a duplicate: {episode['guid']} {episode['title']} "
                  f"({episode['date']}). If it is, add it to corpus/excluded.json and rebuild.")


# ---- Parsing: the same as Lab 1's s1_discover.py ----

def parse_episodes(channel):
    """Return every episode in the <channel> as a dict, oldest first.

    Skips trailers, and episodes with a missing or duplicate guid (with a warning).
    """
    episodes = []
    seen_guids = set()
    for item in channel.findall("item"):
        title = (item.findtext("title") or "").strip()
        if (item.findtext("itunes:episodeType", "", NAMESPACES)).strip() == "trailer":
            continue
        guid = (item.findtext("guid") or "").strip()
        if not guid:
            print(f"  WARNING: skipping episode with no guid: {title}")
            continue
        if guid in seen_guids:
            print(f"  WARNING: skipping episode with duplicate guid {guid}: {title}")
            continue
        seen_guids.add(guid)

        published = email.utils.parsedate_to_datetime(item.findtext("pubDate"))
        enclosure = item.find("enclosure")
        episodes.append({
            "guid": guid,
            "filename": hashlib.blake2b(guid.encode("utf-8"), digest_size=8).hexdigest(),
            "title": title,
            "date": published.date().isoformat(),
            "description": html_to_text(item.findtext("description") or ""),
            "audio_url": enclosure.get("url") if enclosure is not None else None,
            "audio_type": enclosure.get("type") if enclosure is not None else None,
            "duration_seconds": parse_duration(item.findtext("itunes:duration", None, NAMESPACES)),
            "vtt_url": find_vtt_url(item),
            "_published": published,  # full timestamp, only for sorting; removed below
        })
    episodes.sort(key=lambda e: e["_published"])
    for episode in episodes:
        del episode["_published"]
    return episodes


def find_vtt_url(item):
    """Return the url of the item's <podcast:transcript type="text/vtt">, or None."""
    for transcript in item.findall("podcast:transcript", NAMESPACES):
        if transcript.get("type") == "text/vtt":
            return transcript.get("url")
    return None


def parse_duration(text):
    """Convert an <itunes:duration> ("4536", "15:55" or "00:15:55") to whole seconds, or None."""
    if not text or not text.strip():
        return None
    seconds = 0
    for part in text.strip().split(":"):
        seconds = seconds * 60 + float(part)
    return int(seconds)


def html_to_text(text):
    """Strip HTML tags, keeping paragraph and line breaks as newlines."""
    text = re.sub(r"<br\s*/?>|</p>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    lines = [line.strip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


# ---- Files ----

def load_json(path, default):
    """Read a JSON file, or return default if it doesn't exist."""
    if not path.exists():
        return default
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def write_json(data, path):
    """Write data as pretty-printed UTF-8 JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def download(url, path):
    """Stream url to {path}.part, then rename to path once complete. Returns the byte count."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part_path = path.with_name(path.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        with open(part_path, "wb") as f:
            shutil.copyfileobj(response, f)
    os.replace(part_path, path)
    return path.stat().st_size


if __name__ == "__main__":
    main()
