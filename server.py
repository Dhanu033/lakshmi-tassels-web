from __future__ import annotations

import base64
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import urllib.parse
import uuid
from datetime import datetime, timezone
from email.parser import BytesParser
from email.policy import default as email_policy
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR / "public"
IS_VERCEL = bool(os.environ.get("VERCEL"))
UPLOADS_DIR = Path("/tmp/uploads") if IS_VERCEL else (PUBLIC_DIR / "uploads")
DATA_DIR = Path("/tmp") if IS_VERCEL else (BASE_DIR / "data")
DB_PATH = DATA_DIR / "tassels.db"

_DB_READY = False

DEFAULT_ADMIN_USER = "bittu"
DEFAULT_ADMIN_PASS = "bittu@99"
SESSION_COOKIE_NAME = "lakshmi_admin"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_password(password: str, salt: str = "") -> str:
    if not salt:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected = stored_hash.split("$", 1)
    except ValueError:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(actual, expected)


def _connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_db() -> sqlite3.Connection:
    if not _DB_READY or not DB_PATH.exists():
        init_db()
    return _connect_db()


def init_db() -> None:
    global _DB_READY
    if _DB_READY and DB_PATH.exists():
        return
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with _connect_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tassels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                saree_pairing TEXT NOT NULL,
                description TEXT NOT NULL,
                price INTEGER NOT NULL,
                image_url TEXT NOT NULL,
                in_stock INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_code TEXT NOT NULL,
                tassel_id INTEGER,
                tassel_name TEXT NOT NULL,
                unit_price INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                total_price INTEGER NOT NULL,
                image_url TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                customer_phone TEXT,
                customer_notes TEXT,
                created_at TEXT NOT NULL
            )
            """
        )

        defaults = {
            "business_name": "Lakshmi Tassels — Nandyal",
            "store_address": "NANDYAL, NGO'S COLONY",
            "whatsapp_number": "918330924219",
            "offer_banner_enabled": "1",
            "offer_banner_text": "Festive Offer: Handcrafted Bridal Tassels starting at ₹1,250 • Direct WhatsApp Orders",
            "admin_username": DEFAULT_ADMIN_USER,
            "admin_password_hash": hash_password(DEFAULT_ADMIN_PASS),
            "session_secret": secrets.token_hex(32),
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

        count = conn.execute("SELECT COUNT(*) FROM tassels").fetchone()[0]
        if count == 0:
            seed_tassels = [
                (
                    "Emerald Zari & Pearl Kuchu",
                    "Bridal Kuchu",
                    "Attached to Kanjivaram Silk Pallu",
                    "Hand-knotted forest emerald silk strands woven with pure gold zari thread and luminous freshwater pearl drops.",
                    1450,
                    "/uploads/emerald-pearl-kuchu.svg",
                    1,
                    utc_now_iso(),
                ),
                (
                    "Royal Maroon Jhumka Tassel",
                    "Temple Jhumka",
                    "Attached to Banarasi Silk Pallu",
                    "Rich crimson braided silk kuchus finished with antique gold jhumka bells and kundan beadwork along the border.",
                    1850,
                    "/uploads/royal-jhumka-kuchu.svg",
                    1,
                    utc_now_iso(),
                ),
                (
                    "Ivory & Sage Crochet Lace",
                    "Crochet & Pearl",
                    "Attached to Handloom Tissue Saree",
                    "Delicate hand-crocheted botanical lace edging with ivory silk tassels and clustered pearl droplets.",
                    1250,
                    "/uploads/ivory-crochet-kuchu.svg",
                    1,
                    utc_now_iso(),
                ),
                (
                    "Peacock Forest Brass Kuchu",
                    "Silk & Zari",
                    "Attached to Gadwal Silk Saree",
                    "Layered peacock-teal and moss-green twisted silk tassels accented with sculpted antique brass beads.",
                    1600,
                    "/uploads/forest-bead-kuchu.svg",
                    1,
                    utc_now_iso(),
                ),
                (
                    "Bridal Silk Thread & Kundan Bangles",
                    "Bangles",
                    "Custom Matched to Red & Emerald Pattu Sarees",
                    "Hand-wrapped pure silk thread bangles embellished with gold kundan stones and pearl borders.",
                    850,
                    "/uploads/silk-kundan-bangles.svg",
                    1,
                    utc_now_iso(),
                ),
            ]
            conn.executemany(
                """
                INSERT INTO tassels (name, category, saree_pairing, description, price, image_url, in_stock, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                seed_tassels,
            )
        conn.commit()
    _DB_READY = True


def get_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def sign_session(username: str, secret: str) -> str:
    payload = f"{username}:{int(datetime.now(timezone.utc).timestamp())}"
    sig = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}:{sig}".encode("utf-8")).decode("ascii")


def verify_session(token: str, secret: str) -> str | None:
    try:
        raw = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        username, ts_str, sig = raw.rsplit(":", 2)
        payload = f"{username}:{ts_str}"
        expected = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        # 7-day expiry
        if int(datetime.now(timezone.utc).timestamp()) - int(ts_str) > 7 * 86400:
            return None
        return username
    except Exception:
        return None


def sanitize_whatsapp_number(number: str) -> str:
    return re.sub(r"\D+", "", number or "")


def row_to_tassel(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "sareePairing": row["saree_pairing"],
        "description": row["description"],
        "price": row["price"],
        "imageUrl": row["image_url"],
        "inStock": bool(row["in_stock"]),
        "createdAt": row["created_at"],
    }


def row_to_order(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "orderCode": row["order_code"],
        "tasselId": row["tassel_id"],
        "tasselName": row["tassel_name"],
        "unitPrice": row["unit_price"],
        "quantity": row["quantity"],
        "totalPrice": row["total_price"],
        "imageUrl": row["image_url"],
        "customerName": row["customer_name"],
        "customerPhone": row["customer_phone"],
        "customerNotes": row["customer_notes"],
        "createdAt": row["created_at"],
    }


class TasselsHandler(BaseHTTPRequestHandler):
    server_version = "LakshmiTassels/1.0"

    def log_message(self, format: str, *args) -> None:
        # Keep console output clean and concise
        pass

    def send_json(self, status: int, data: dict, headers: dict | None = None) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > 12 * 1024 * 1024:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def get_current_admin(self, conn: sqlite3.Connection) -> str | None:
        cookie_header = self.headers.get("Cookie", "")
        if not cookie_header:
            return None
        cookie = SimpleCookie()
        cookie.load(cookie_header)
        morsel = cookie.get(SESSION_COOKIE_NAME)
        if not morsel:
            return None
        secret = get_setting(conn, "session_secret")
        return verify_session(morsel.value, secret)

    def require_admin(self, conn: sqlite3.Connection) -> str | None:
        admin = self.get_current_admin(conn)
        if not admin:
            self.send_json(401, {"error": "Authentication required"})
            return None
        return admin

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self.send_json(200, {"ok": True})
            return

        if path == "/api/catalog":
            with get_db() as conn:
                rows = conn.execute("SELECT * FROM tassels ORDER BY id DESC").fetchall()
                wa = sanitize_whatsapp_number(get_setting(conn, "whatsapp_number"))
                biz = get_setting(conn, "business_name", "Lakshmi Tassels — Nandyal")
                addr = get_setting(conn, "store_address", "NANDYAL, NGO'S COLONY")
                banner_enabled = get_setting(conn, "offer_banner_enabled", "1") == "1"
                banner_text = get_setting(conn, "offer_banner_text", "")
            self.send_json(
                200,
                {
                    "settings": {
                        "businessName": biz,
                        "storeAddress": addr,
                        "whatsappNumber": wa,
                        "hasWhatsappNumber": bool(wa),
                        "offerBannerEnabled": banner_enabled,
                        "offerBannerText": banner_text,
                    },
                    "tassels": [row_to_tassel(r) for r in rows],
                },
            )
            return

        if path == "/api/admin/me":
            with get_db() as conn:
                admin = self.get_current_admin(conn)
            self.send_json(200, {"authenticated": bool(admin), "username": admin or ""})
            return

        if path == "/api/admin/dashboard":
            with get_db() as conn:
                admin = self.require_admin(conn)
                if not admin:
                    return
                tassels = conn.execute("SELECT * FROM tassels ORDER BY id DESC").fetchall()
                orders = conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 50").fetchall()
                wa = get_setting(conn, "whatsapp_number")
                biz = get_setting(conn, "business_name", "Lakshmi Tassels — Nandyal")
                addr = get_setting(conn, "store_address", "NANDYAL, NGO'S COLONY")
                banner_enabled = get_setting(conn, "offer_banner_enabled", "1") == "1"
                banner_text = get_setting(conn, "offer_banner_text", "")
            self.send_json(
                200,
                {
                    "settings": {
                        "businessName": biz,
                        "storeAddress": addr,
                        "whatsappNumber": wa,
                        "adminUsername": admin,
                        "offerBannerEnabled": banner_enabled,
                        "offerBannerText": banner_text,
                    },
                    "tassels": [row_to_tassel(r) for r in tassels],
                    "orders": [row_to_order(r) for r in orders],
                },
            )
            return

        # Serve static files from public/
        self.serve_static(path)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/admin/login":
            try:
                data = self.read_json_body()
            except Exception:
                self.send_json(400, {"error": "Invalid JSON"})
                return
            username = str(data.get("username", "")).strip()
            password = str(data.get("password", ""))
            with get_db() as conn:
                expected_user = get_setting(conn, "admin_username", DEFAULT_ADMIN_USER)
                expected_hash = get_setting(conn, "admin_password_hash")
                if username != expected_user or not verify_password(password, expected_hash):
                    self.send_json(401, {"error": "Invalid username or password"})
                    return
                secret = get_setting(conn, "session_secret")
                token = sign_session(username, secret)
            self.send_json(
                200,
                {"ok": True, "username": username},
                headers={"Set-Cookie": f"{SESSION_COOKIE_NAME}={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=604800"},
            )
            return

        if path == "/api/admin/logout":
            self.send_json(
                200,
                {"ok": True},
                headers={"Set-Cookie": f"{SESSION_COOKIE_NAME}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"},
            )
            return

        if path == "/api/admin/settings":
            try:
                data = self.read_json_body()
            except Exception:
                self.send_json(400, {"error": "Invalid JSON"})
                return
            with get_db() as conn:
                if not self.require_admin(conn):
                    return
                wa = sanitize_whatsapp_number(str(data.get("whatsappNumber", "")))
                biz = str(data.get("businessName", "")).strip() or "Lakshmi Tassels — Nandyal"
                addr = str(data.get("storeAddress", "")).strip() or "NANDYAL, NGO'S COLONY"
                banner_enabled = "1" if data.get("offerBannerEnabled", True) else "0"
                banner_text = str(data.get("offerBannerText", "")).strip()
                if not wa or len(wa) < 8:
                    self.send_json(400, {"error": "Please enter a valid WhatsApp number with country code (e.g. 918330924219)."})
                    return
                conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('whatsapp_number', ?)", (wa,))
                conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('business_name', ?)", (biz,))
                conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('store_address', ?)", (addr,))
                conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('offer_banner_enabled', ?)", (banner_enabled,))
                conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('offer_banner_text', ?)", (banner_text,))
                new_password = str(data.get("newPassword", "")).strip()
                if new_password:
                    if len(new_password) < 6:
                        self.send_json(400, {"error": "New password must be at least 6 characters."})
                        return
                    conn.execute(
                        "INSERT OR REPLACE INTO settings (key, value) VALUES ('admin_password_hash', ?)",
                        (hash_password(new_password),),
                    )
                conn.commit()
            self.send_json(200, {"ok": True, "whatsappNumber": wa, "businessName": biz})
            return

        if path == "/api/admin/upload":
            with get_db() as conn:
                if not self.require_admin(conn):
                    return
            content_type = self.headers.get("Content-Type", "")
            if content_type.startswith("multipart/form-data"):
                self.handle_multipart_upload(content_type)
            else:
                self.handle_dataurl_upload()
            return

        if path == "/api/admin/tassels":
            try:
                data = self.read_json_body()
            except Exception:
                self.send_json(400, {"error": "Invalid JSON"})
                return
            name = str(data.get("name", "")).strip()
            category = str(data.get("category", "")).strip() or "Bridal Kuchu"
            saree_pairing = str(data.get("sareePairing", "")).strip() or "Attached to Silk Saree Pallu"
            description = str(data.get("description", "")).strip()
            image_url = str(data.get("imageUrl", "")).strip()
            try:
                price = int(data.get("price", 0))
            except (TypeError, ValueError):
                price = 0
            if not name or price <= 0 or not image_url:
                self.send_json(400, {"error": "Name, valid price (> 0), and image are required."})
                return
            with get_db() as conn:
                if not self.require_admin(conn):
                    return
                cur = conn.execute(
                    """
                    INSERT INTO tassels (name, category, saree_pairing, description, price, image_url, in_stock, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                    """,
                    (name, category, saree_pairing, description, price, image_url, utc_now_iso()),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM tassels WHERE id = ?", (cur.lastrowid,)).fetchone()
            self.send_json(201, {"ok": True, "tassel": row_to_tassel(row)})
            return

        if path == "/api/orders":
            try:
                data = self.read_json_body()
            except Exception:
                self.send_json(400, {"error": "Invalid JSON"})
                return
            customer_name = str(data.get("customerName", "")).strip()
            customer_phone = str(data.get("customerPhone", "")).strip()
            customer_notes = str(data.get("customerNotes", "")).strip()
            origin = str(data.get("origin", "")).strip().rstrip("/")
            try:
                tassel_id = int(data.get("tasselId", 0))
                quantity = max(1, min(50, int(data.get("quantity", 1))))
            except (TypeError, ValueError):
                self.send_json(400, {"error": "Invalid tassel or quantity."})
                return
            if not customer_name:
                self.send_json(400, {"error": "Please enter your name before sending the order."})
                return

            with get_db() as conn:
                tassel = conn.execute("SELECT * FROM tassels WHERE id = ?", (tassel_id,)).fetchone()
                if not tassel:
                    self.send_json(404, {"error": "Selected saree tassel not found."})
                    return
                wa = sanitize_whatsapp_number(get_setting(conn, "whatsapp_number"))
                biz = get_setting(conn, "business_name", "Lakshmi Saree Tassels")
                unit_price = int(tassel["price"])
                total_price = unit_price * quantity
                order_code = f"LT-{secrets.token_hex(3).upper()}"
                conn.execute(
                    """
                    INSERT INTO orders (
                        order_code, tassel_id, tassel_name, unit_price, quantity, total_price,
                        image_url, customer_name, customer_phone, customer_notes, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_code,
                        tassel["id"],
                        tassel["name"],
                        unit_price,
                        quantity,
                        total_price,
                        tassel["image_url"],
                        customer_name,
                        customer_phone,
                        customer_notes,
                        utc_now_iso(),
                    ),
                )
                conn.commit()

            full_image_url = tassel["image_url"]
            if full_image_url.startswith("/") and origin:
                full_image_url = f"{origin}{full_image_url}"

            lines = [
                f"Namaste {biz}! New Saree Tassel Order ({order_code})",
                "",
                f"*Customer Name:* {customer_name}",
            ]
            if customer_phone:
                lines.append(f"*Customer Phone:* {customer_phone}")
            lines.extend(
                [
                    f"*Design:* {tassel['name']}",
                    f"*Pairing:* {tassel['saree_pairing']}",
                    f"*Unit Price:* ₹{unit_price:,}",
                    f"*Quantity:* {quantity}",
                    f"*Total Price:* ₹{total_price:,}",
                    f"*Design Image:* {full_image_url}",
                ]
            )
            if customer_notes:
                lines.append(f"*Saree Color / Notes:* {customer_notes}")
            lines.append("")
            lines.append("Please confirm availability and next steps.")

            message = "\n".join(lines)
            encoded_msg = urllib.parse.quote(message)
            whatsapp_url = f"https://wa.me/{wa}?text={encoded_msg}" if wa else f"https://wa.me/?text={encoded_msg}"

            self.send_json(
                201,
                {
                    "ok": True,
                    "order": {
                        "orderCode": order_code,
                        "tasselName": tassel["name"],
                        "unitPrice": unit_price,
                        "quantity": quantity,
                        "totalPrice": total_price,
                        "imageUrl": full_image_url,
                        "customerName": customer_name,
                    },
                    "whatsappNumber": wa,
                    "whatsappMessage": message,
                    "whatsappUrl": whatsapp_url,
                },
            )
            return

        self.send_json(404, {"error": "Not found"})

    def do_PUT(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        m = re.fullmatch(r"/api/admin/tassels/(\d+)", parsed.path)
        if not m:
            self.send_json(404, {"error": "Not found"})
            return
        tassel_id = int(m.group(1))
        try:
            data = self.read_json_body()
        except Exception:
            self.send_json(400, {"error": "Invalid JSON"})
            return

        with get_db() as conn:
            if not self.require_admin(conn):
                return
            existing = conn.execute("SELECT * FROM tassels WHERE id = ?", (tassel_id,)).fetchone()
            if not existing:
                self.send_json(404, {"error": "Tassel not found"})
                return
            name = str(data.get("name", existing["name"])).strip() or existing["name"]
            category = str(data.get("category", existing["category"])).strip() or existing["category"]
            saree_pairing = str(data.get("sareePairing", existing["saree_pairing"])).strip() or existing["saree_pairing"]
            description = str(data.get("description", existing["description"])).strip()
            image_url = str(data.get("imageUrl", existing["image_url"])).strip() or existing["image_url"]
            in_stock = 1 if data.get("inStock", bool(existing["in_stock"])) else 0
            try:
                price = int(data.get("price", existing["price"]))
            except (TypeError, ValueError):
                price = existing["price"]
            if price <= 0:
                self.send_json(400, {"error": "Price must be greater than 0"})
                return
            conn.execute(
                """
                UPDATE tassels
                SET name = ?, category = ?, saree_pairing = ?, description = ?, price = ?, image_url = ?, in_stock = ?
                WHERE id = ?
                """,
                (name, category, saree_pairing, description, price, image_url, in_stock, tassel_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM tassels WHERE id = ?", (tassel_id,)).fetchone()
        self.send_json(200, {"ok": True, "tassel": row_to_tassel(updated)})

    def do_DELETE(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        m = re.fullmatch(r"/api/admin/tassels/(\d+)", parsed.path)
        if not m:
            self.send_json(404, {"error": "Not found"})
            return
        tassel_id = int(m.group(1))
        with get_db() as conn:
            if not self.require_admin(conn):
                return
            conn.execute("DELETE FROM tassels WHERE id = ?", (tassel_id,))
            conn.commit()
        self.send_json(200, {"ok": True})

    def handle_multipart_upload(self, content_type: str) -> None:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > 10 * 1024 * 1024:
            self.send_json(400, {"error": "File too large (max 10 MB) or empty."})
            return
        body = self.rfile.read(length)
        header_bytes = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
        msg = BytesParser(policy=email_policy).parsebytes(header_bytes + body)
        for part in msg.iter_parts():
            if part.get_param("name", header="content-disposition") == "file":
                filename = part.get_filename() or "upload.png"
                ext = Path(filename).suffix.lower()
                if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                    ext = ".png"
                payload = part.get_payload(decode=True)
                if not payload:
                    break
                out_name = f"{uuid.uuid4().hex[:12]}{ext}"
                if IS_VERCEL:
                    mime = "image/jpeg" if ext in {".jpg", ".jpeg"} else f"image/{ext.lstrip('.')}"
                    b64 = base64.b64encode(payload).decode("ascii")
                    self.send_json(200, {"ok": True, "imageUrl": f"data:{mime};base64,{b64}"})
                    return
                (UPLOADS_DIR / out_name).write_bytes(payload)
                self.send_json(200, {"ok": True, "imageUrl": f"/uploads/{out_name}"})
                return
        self.send_json(400, {"error": "No image file found in upload."})

    def handle_dataurl_upload(self) -> None:
        try:
            data = self.read_json_body()
        except Exception:
            self.send_json(400, {"error": "Invalid JSON"})
            return
        data_url = str(data.get("dataUrl", ""))
        m = re.match(r"^data:image/(png|jpeg|jpg|webp|gif);base64,(.+)$", data_url, re.IGNORECASE | re.DOTALL)
        if not m:
            self.send_json(400, {"error": "Invalid image data"})
            return
        ext = "." + m.group(1).lower().replace("jpeg", "jpg")
        raw = base64.b64decode(m.group(2))
        out_name = f"{uuid.uuid4().hex[:12]}{ext}"
        (UPLOADS_DIR / out_name).write_bytes(raw)
        self.send_json(200, {"ok": True, "imageUrl": f"/uploads/{out_name}"})

    def serve_static(self, req_path: str) -> None:
        rel = urllib.parse.unquote(req_path.lstrip("/"))
        if not rel or rel == "admin":
            rel = "index.html"
        target = (PUBLIC_DIR / rel).resolve()
        if not str(target).startswith(str(PUBLIC_DIR.resolve())) or not target.is_file():
            self.send_error(404, "File not found")
            return
        mime, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".woff2":
            mime = "font/woff2"
        elif target.suffix == ".svg":
            mime = "image/svg+xml"
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run_server(port: int = 8000) -> None:
    init_db()
    server = ThreadingHTTPServer(("127.0.0.1", port), TasselsHandler)
    print(f"Lakshmi Saree Tassels server listening on http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run_server(int(os.environ.get("PORT", "8000")))
