import datetime, json, os, sqlite3, zipfile

DB_FILE = "noble_floor_v7.db"
CONFIG_FILE = "noble_floor_config.json"

DEFAULT_CONFIG = {
    "machines": [
        {"name": "Machine 1", "heads": 25, "yards": 10.0},
        {"name": "Machine 2", "heads": 25, "yards": 10.0},
        {"name": "Machine 3", "heads": 24, "yards": 9.5},
        {"name": "Machine 4", "heads": 28, "yards": 11.0},
    ],
    "cones": [
        {"name": "4,000m Standard", "ratio": 750000},
        {"name": "5,000m Large", "ratio": 950000},
        {"name": "3,000m Zari/Metallic", "ratio": 550000},
        {"name": "1,000m Mini Cone", "ratio": 180000},
    ],
    "cloth_types": ["Lawn", "Cotton", "Chiffon", "Organza", "Velvet", "Silk", "Karandi", "Khaddar"],
    "cloth_units": ["Yards", "Pieces", "Thaan / Bundle"],
    "emb_types": ["Flat / Normal", "Multi-Head", "Schiffli", "Cross-Stitch", "Applique", "3D Puff", "Chain / Aari"],
    "thread_types": ["Viscose / Rayon", "Polyester", "Zari / Metallic", "Cotton", "Anchor"],
    "attachments": ["Thread Only", "Single Sequin", "Twin Sequin", "Cording / Dori", "Beads / Moti", "Boring / Cutwork"],
    "bobbin_percent": 35,
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for k, v in DEFAULT_CONFIG.items():
                    data.setdefault(k, v)
                for m in data.get("machines", []):
                    m.setdefault("yards", 10.0)
                return data
        except Exception:
            pass
    save_config(DEFAULT_CONFIG)
    return dict(DEFAULT_CONFIG)

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS thread_stock (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                shade_code TEXT, color_name TEXT, brand TEXT,
                cone_type TEXT, qty_in_stock INTEGER, min_alert INTEGER, updated_at TEXT
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS raw_cloth_stock (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                party_name TEXT, cloth_type TEXT, unit_type TEXT,
                qty_avail REAL, updated_at TEXT
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS ready_stock (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                party_name TEXT, design_name TEXT, cloth_type TEXT,
                unit_type TEXT, qty_ready REAL, updated_at TEXT
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS floor_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT, party_name TEXT, machine TEXT, mach_yards REAL,
                operator_name TEXT, design_name TEXT, cloth_type TEXT, unit_type TEXT,
                emb_type TEXT, thread_type TEXT, attachment TEXT, stitches_per_pc INTEGER,
                heads INTEGER, qty_total REAL, qty_rem REAL,
                repeats_total INTEGER, repeats_rem INTEGER, total_stitches INTEGER,
                stock_id INTEGER, raw_cloth_id INTEGER, thread_label TEXT,
                exact_cones REAL, cones_issued INTEGER, cones_returned INTEGER DEFAULT 0,
                status TEXT
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS daily_work_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                work_date TEXT, floor_job_id INTEGER, party_name TEXT, machine TEXT,
                operator_name TEXT, design_name TEXT, repeats_done INTEGER,
                qty_done REAL, unit_type TEXT, stitches_done INTEGER, fault_note TEXT
            )"""
        )

def read_dst_info(filepath):
    if filepath.lower().endswith(".zip"):
        with zipfile.ZipFile(filepath, "r") as zf:
            dst_files = [n for n in zf.namelist() if n.lower().endswith(".dst")]
            if not dst_files:
                return 0, 1, os.path.splitext(os.path.basename(filepath))[0]
            header = zf.read(dst_files[0])[:512].decode("ascii", errors="ignore")
            clean_name = os.path.splitext(os.path.basename(dst_files[0]))[0]
    else:
        with open(filepath, "rb") as f:
            header = f.read(512).decode("ascii", errors="ignore")
        clean_name = os.path.splitext(os.path.basename(filepath))[0]

    stitches, colors = 0, 1
    for part in header.split("\r"):
        part = part.strip()
        if part.startswith("ST:"):
            stitches = int(part.replace("ST:", "").strip())
        elif part.startswith("CO:"):
            colors = int(part.replace("CO:", "").strip()) + 1
    return stitches, colors, clean_name
