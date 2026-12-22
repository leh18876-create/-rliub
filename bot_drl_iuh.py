import json
import os
import requests
from bs4 import BeautifulSoup

ACTIVITIES_URL = os.getenv("IUH_ACTIVITIES_URL", "https://doantn.iuh.edu.vn/doanvien.html")
IUH_COOKIE = os.getenv("IUH_COOKIE", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

SEEN_FILE = "seen_activities.json"


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_seen(seen_ids):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(seen_ids), f, ensure_ascii=False, indent=2)


def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "disable_web_page_preview": True,
    }
    res = requests.post(url, json=payload, timeout=15)
    res.raise_for_status()


def fetch_activities():
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
        ),
        "Cookie": IUH_COOKIE,
    }
    res = requests.get(ACTIVITIES_URL, headers=headers, timeout=20)
    res.raise_for_status()

    if "Mã xác nhận" in res.text and "Đăng nhập bằng tài khoản cổng sinh viên" in res.text:
        raise PermissionError("SESSION_EXPIRED")

    soup = BeautifulSoup(res.text, "html.parser")
    activities = []

    for row in soup.select("table tr, .list-group-item, .card"):
        title = " ".join(row.get_text(" ", strip=True).split())
        if not title or len(title) < 10:
            continue
        link_el = row.select_one("a[href]")
        link = link_el["href"] if link_el else ACTIVITIES_URL
        if link.startswith("/"):
            link = "https://doantn.iuh.edu.vn" + link
        activities.append({"id": title[:120], "title": title[:250], "link": link})

    return activities


def main():
    if not all([IUH_COOKIE, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID]):
        raise ValueError("Thiếu IUH_COOKIE, TELEGRAM_BOT_TOKEN hoặc TELEGRAM_CHAT_ID.")

    seen_ids = load_seen()

    try:
        activities = fetch_activities()
    except PermissionError:
        send_telegram("⚠️ Phiên đăng nhập doantn.iuh.edu.vn đã hết hạn. Vui lòng cập nhật lại IUH_COOKIE.")
        return

    new_items = [a for a in activities if a["id"] not in seen_ids]
    if not new_items:
        print("Không có hoạt động mới.")
        return

    if not seen_ids:
        seen_ids.update(a["id"] for a in activities)
        save_seen(seen_ids)
        send_telegram(f"✅ Đã khởi tạo bot! Đang theo dõi {len(seen_ids)} hoạt động hiện có.")
        return

    for act in new_items:
        msg = f"📢 Hoạt động rèn luyện mới:\n• {act['title']}\n🔗 {act['link']}"
        send_telegram(msg)
        seen_ids.add(act["id"])

    save_seen(seen_ids)


if __name__ == "__main__":
    main()
