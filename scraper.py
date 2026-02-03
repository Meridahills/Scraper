import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

EMAIL_REGEX = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
TELEGRAM_REGEX = re.compile(r"(?<!\w)@([A-Za-z0-9_]{4,32})(?!\w)")
WHATSAPP_REGEX = re.compile(r"https?://(?:wa\.me|api\.whatsapp\.com)/[^\s]+", re.IGNORECASE)
DISCORD_REGEX = re.compile(r"https?://(?:discord\.gg|discord\.com/invite)/[^\s]+", re.IGNORECASE)


@dataclass
class ScrapeResult:
    platform: str = ""
    profile_url: str = ""
    username: str = ""
    display_name: str = ""
    bio_text: str = ""
    emails: List[str] = field(default_factory=list)
    telegram_usernames: List[str] = field(default_factory=list)
    social_links: Dict[str, List[str]] = field(
        default_factory=lambda: {
            "youtube": [],
            "twitter": [],
            "instagram": [],
            "telegram": [],
            "websites": [],
            "whatsapp": [],
            "discord": [],
        }
    )

    def to_dict(self) -> Dict[str, object]:
        return {
            "platform": self.platform,
            "profile_url": self.profile_url,
            "username": self.username,
            "display_name": self.display_name,
            "bio_text": self.bio_text,
            "emails": self.emails,
            "telegram_usernames": self.telegram_usernames,
            "social_links": {
                "youtube": self.social_links.get("youtube", []),
                "twitter": self.social_links.get("twitter", []),
                "instagram": self.social_links.get("instagram", []),
                "telegram": self.social_links.get("telegram", []),
                "websites": self.social_links.get("websites", []),
            },
        }


SUPPORTED_PLATFORMS = {
    "youtube": ["youtube.com", "youtu.be"],
    "twitter": ["twitter.com", "x.com"],
    "instagram": ["instagram.com"],
    "telegram": ["t.me", "telegram.me"],
}


def detect_platform(url: str) -> Optional[str]:
    try:
        host = urlparse(url).netloc.lower()
    except Exception:
        return None
    for platform, hosts in SUPPORTED_PLATFORMS.items():
        if any(host.endswith(h) for h in hosts):
            return platform
    return None


def normalize_url(url: str) -> str:
    url = url.strip()
    if not url:
        return url
    if not url.startswith("http"):
        return f"https://{url.lstrip('/') }"
    return url


def dedupe(items: List[str]) -> List[str]:
    seen = set()
    ordered = []
    for item in items:
        clean = item.strip()
        if not clean:
            continue
        if clean in seen:
            continue
        seen.add(clean)
        ordered.append(clean)
    return ordered


def extract_links_and_contacts(text: str, links: List[str]) -> Dict[str, List[str]]:
    emails = EMAIL_REGEX.findall(text)
    telegram_usernames = [m.group(1) for m in TELEGRAM_REGEX.finditer(text)]
    whatsapp_links = WHATSAPP_REGEX.findall(" ".join(links) + " " + text)
    discord_links = DISCORD_REGEX.findall(" ".join(links) + " " + text)

    social_links = {
        "youtube": [],
        "twitter": [],
        "instagram": [],
        "telegram": [],
        "websites": [],
        "whatsapp": [],
        "discord": [],
    }

    for link in links:
        normalized = normalize_url(link)
        host = urlparse(normalized).netloc.lower()
        if any(h in host for h in SUPPORTED_PLATFORMS["youtube"]):
            social_links["youtube"].append(normalized)
        elif any(h in host for h in SUPPORTED_PLATFORMS["twitter"]):
            social_links["twitter"].append(normalized)
        elif any(h in host for h in SUPPORTED_PLATFORMS["instagram"]):
            social_links["instagram"].append(normalized)
        elif any(h in host for h in SUPPORTED_PLATFORMS["telegram"]):
            social_links["telegram"].append(normalized)
        elif "wa.me" in host or "whatsapp" in host:
            social_links["whatsapp"].append(normalized)
        elif "discord.gg" in host or "discord.com" in host:
            social_links["discord"].append(normalized)
        elif host:
            social_links["websites"].append(normalized)

    return {
        "emails": dedupe(emails),
        "telegram_usernames": dedupe(telegram_usernames),
        "whatsapp": dedupe(whatsapp_links),
        "discord": dedupe(discord_links),
        "social_links": {k: dedupe(v) for k, v in social_links.items()},
    }


def fetch_page(url: str) -> str:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    }
    response = requests.get(url, headers=headers, timeout=15)
    if response.status_code == 403:
        raise PermissionError("Profile is private or restricted")
    response.raise_for_status()
    return response.text


def parse_meta(soup: BeautifulSoup, key: str) -> str:
    tag = soup.find("meta", property=key) or soup.find("meta", attrs={"name": key})
    if tag and tag.get("content"):
        return tag["content"].strip()
    return ""


def extract_links_from_soup(soup: BeautifulSoup, base_url: str) -> List[str]:
    links = []
    for anchor in soup.select("a[href]"):
        href = anchor.get("href", "").strip()
        if not href:
            continue
        links.append(urljoin(base_url, href))
    return dedupe(links)


def scrape_youtube(url: str) -> ScrapeResult:
    html = fetch_page(url)
    soup = BeautifulSoup(html, "html.parser")
    title = parse_meta(soup, "og:title")
    description = parse_meta(soup, "og:description")
    display_name = title.replace(" - YouTube", "").strip() if title else ""
    username = ""
    if "@" in title:
        parts = title.split("@")
        username = f"@{parts[-1].split()[0]}" if parts else ""
    result = ScrapeResult(
        platform="youtube",
        profile_url=url,
        username=username,
        display_name=display_name,
        bio_text=description,
    )
    links = extract_links_from_soup(soup, url)
    extracted = extract_links_and_contacts(result.bio_text, links)
    result.emails = extracted["emails"]
    result.telegram_usernames = extracted["telegram_usernames"]
    result.social_links = extracted["social_links"]
    result.social_links["whatsapp"] = extracted["whatsapp"]
    result.social_links["discord"] = extracted["discord"]
    return result


def scrape_twitter(url: str) -> ScrapeResult:
    html = fetch_page(url)
    soup = BeautifulSoup(html, "html.parser")
    title = parse_meta(soup, "og:title")
    description = parse_meta(soup, "og:description")
    display_name = title.split("(")[0].strip() if title else ""
    username = ""
    if "(" in title and ")" in title:
        username = title.split("(")[-1].split(")")[0].strip()
    result = ScrapeResult(
        platform="twitter",
        profile_url=url,
        username=username,
        display_name=display_name,
        bio_text=description,
    )
    links = extract_links_from_soup(soup, url)
    extracted = extract_links_and_contacts(result.bio_text, links)
    result.emails = extracted["emails"]
    result.telegram_usernames = extracted["telegram_usernames"]
    result.social_links = extracted["social_links"]
    result.social_links["whatsapp"] = extracted["whatsapp"]
    result.social_links["discord"] = extracted["discord"]
    return result


def scrape_instagram(url: str) -> ScrapeResult:
    html = fetch_page(url)
    soup = BeautifulSoup(html, "html.parser")
    title = parse_meta(soup, "og:title")
    description = parse_meta(soup, "og:description")
    display_name = title.split("(")[0].strip() if title else ""
    username = ""
    if "(" in title and ")" in title:
        username = title.split("(")[-1].split(")")[0].strip()
    result = ScrapeResult(
        platform="instagram",
        profile_url=url,
        username=username,
        display_name=display_name,
        bio_text=description,
    )
    links = extract_links_from_soup(soup, url)
    extracted = extract_links_and_contacts(result.bio_text, links)
    result.emails = extracted["emails"]
    result.telegram_usernames = extracted["telegram_usernames"]
    result.social_links = extracted["social_links"]
    result.social_links["whatsapp"] = extracted["whatsapp"]
    result.social_links["discord"] = extracted["discord"]
    return result


def scrape_telegram(url: str) -> ScrapeResult:
    html = fetch_page(url)
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one(".tgme_page_title")
    display_name = title.get_text(strip=True) if title else parse_meta(soup, "og:title")
    description = soup.select_one(".tgme_page_description")
    bio_text = description.get_text(" ", strip=True) if description else parse_meta(soup, "og:description")
    username = ""
    handle_tag = soup.select_one(".tgme_page_username")
    if handle_tag:
        username = handle_tag.get_text(strip=True)
    result = ScrapeResult(
        platform="telegram",
        profile_url=url,
        username=username,
        display_name=display_name,
        bio_text=bio_text,
    )
    links = extract_links_from_soup(soup, url)
    extracted = extract_links_and_contacts(result.bio_text, links)
    result.emails = extracted["emails"]
    result.telegram_usernames = extracted["telegram_usernames"]
    result.social_links = extracted["social_links"]
    result.social_links["whatsapp"] = extracted["whatsapp"]
    result.social_links["discord"] = extracted["discord"]
    return result


def scrape_profile(url: str) -> ScrapeResult:
    normalized = normalize_url(url)
    platform = detect_platform(normalized)
    if not platform:
        raise ValueError("This platform is not supported yet")
    if platform == "youtube":
        return scrape_youtube(normalized)
    if platform == "twitter":
        return scrape_twitter(normalized)
    if platform == "instagram":
        return scrape_instagram(normalized)
    if platform == "telegram":
        return scrape_telegram(normalized)
    raise ValueError("This platform is not supported yet")
