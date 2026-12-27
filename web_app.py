import datetime, io, json, math, os, zipfile
import pandas as pd
import psycopg2
import streamlit as st

st.set_page_config(page_title="NOBLE EMBROIDERY", page_icon="🧵", layout="wide")

DEFAULT_CFG = {
    "machines": [
        {"name": "Machine 1", "heads": 20, "yards": 10.0},
        {"name": "Machine 2", "heads": 24, "yards": 12.0},
        {"name": "Machine 3", "heads": 20, "yards": 10.0},
        {"name": "Machine 4", "heads": 15, "yards": 7.5},
    ],
    "cloth_types": ["Lawn", "Chiffon", "Organza", "Silk", "Cotton", "Velvet", "Net", "Khaddar"],
    "cloth_units": ["Yards", "Pieces", "Thaan", "Gaz", "Meters"],
    "emb_types": ["Multi-Head", "Flat", "Dori / Cording", "Schiffli"],
    "thread_types": ["Viscose 120D/2", "Polyester 120D/2", "Zari / Metallic", "Cotton Thread"],
    "attachments": ["None", "Single Sequin", "Twin Sequin", "Cording", "Beads"],
    "cones": [
        {"name": "Standard Cone (4000m)", "ratio": 750000},
        {"name": "Mini Cone (1000m)", "ratio": 190000},
        {"name": "Jumbo Cone (5000m)", "ratio": 950000},
        {"name": "Zari Cone", "ratio": 450000},
    ],
}

@st.cache_resource
def _db_conn():
    conn = psycopg2.connect(st.secrets["DATABASE_URL"])
    conn.autocommit = True
    return conn

def run_query(sql, params=None, fetch=False):
    for _ in range(2):
        try:
            conn = _db_conn()
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.fetchall() if fetch else None
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            st.cache_resource.clear()

def init_db():
    run_query("""CREATE TABLE IF NOT EXISTS app_config (id INT PRIMARY KEY, data TEXT NOT NULL)""")
    run_query("""CREATE TABLE IF NOT EXISTS thread_stock (
        id SERIAL PRIMARY KEY, shade_code TEXT, color_name TEXT, brand TEXT,
        cone_type TEXT, qty_in_stock INT DEFAULT 0, updated_at TEXT)""")
    run_query("""CREATE TABLE IF NOT EXISTS raw_cloth_stock (
        id SERIAL PRIMARY KEY, party_name TEXT, cloth_type TEXT,
        unit_type TEXT, qty_avail DOUBLE PRECISION DEFAULT 0, updated_at TEXT)""")
    run_query("""CREATE TABLE IF NOT EXISTS ready_stock (
        id SERIAL PRIMARY KEY, party_name TEXT, design_name TEXT, cloth_type TEXT,
        unit_type TEXT, qty_ready DOUBLE PRECISION DEFAULT 0, updated_at TEXT)""")
    run_query("""CREATE TABLE IF NOT EXISTS floor_logs (
        id SERIAL PRIMARY KEY, created_at TEXT, party_name TEXT, machine TEXT,
        mach_yards DOUBLE PRECISION, operator_name TEXT, design_name TEXT,
        cloth_type TEXT, unit_type TEXT, emb_type TEXT, thread_type TEXT, attachment TEXT,
        stitches_per_pc INT, heads INT, qty_total DOUBLE PRECISION, qty_rem DOUBLE PRECISION,
        repeats_total DOUBLE PRECISION, repeats_rem DOUBLE PRECISION, total_stitches BIGINT,
        stock_id INT, raw_cloth_id INT, thread_label TEXT, exact_cones DOUBLE PRECISION,
        cones_issued INT, cones_returned INT DEFAULT 0, status TEXT)""")
    run_query("""CREATE TABLE IF NOT EXISTS daily_work_logs (
        id SERIAL PRIMARY KEY, work_date TEXT, floor_job_id INT, party_name TEXT,
        machine TEXT, operator_name TEXT, design_name TEXT, repeats_done DOUBLE PRECISION,
        qty_done DOUBLE PRECISION, unit_type TEXT, stitches_done BIGINT, fault_note TEXT)""")
    rows = run_query("SELECT data FROM app_config WHERE id=1", fetch=True)
    if not rows:
        run_query("INSERT INTO app_config (id, data) VALUES (1, %s)", (json.dumps(DEFAULT_CFG),))

@st.cache_data(ttl=120)
def load_cfg():
    rows = run_query("SELECT data FROM app_config WHERE id=1", fetch=True)
    return json.loads(rows[0][0]) if rows else DEFAULT_CFG

def save_cfg(cfg):
    run_query("UPDATE app_config SET data=%s WHERE id=1", (json.dumps(cfg),))
    st.cache_data.clear()

@st.cache_data(ttl=45)
def get_kpis():
    rows = run_query("""SELECT
        (SELECT COUNT(*) FROM floor_logs WHERE qty_rem > 0 OR repeats_rem > 0),
        (SELECT COALESCE(SUM(qty_in_stock), 0) FROM thread_stock),
        (SELECT COUNT(*) FROM raw_cloth_stock WHERE qty_avail > 0),
        (SELECT COUNT(*) FROM ready_stock WHERE qty_ready > 0)""", fetch=True)
    return rows[0] if rows else (0, 0, 0, 0)

@st.cache_data(ttl=45)
def get_thread():
    return run_query("SELECT id, shade_code, color_name, brand, cone_type, qty_in_stock, updated_at FROM thread_stock ORDER BY shade_code", fetch=True) or []

@st.cache_data(ttl=45)
def get_raw_cloth():
    return run_query("SELECT id, party_name, cloth_type, unit_type, qty_avail, updated_at FROM raw_cloth_stock ORDER BY party_name, id DESC", fetch=True) or []

@st.cache_data(ttl=45)
def get_ready_stock():
    return run_query("SELECT id, party_name, design_name, cloth_type, qty_ready, unit_type, updated_at FROM ready_stock WHERE qty_ready > 0 ORDER BY id DESC", fetch=True) or []

@st.cache_data(ttl=45)
def get_jobs():
    return run_query("SELECT id, created_at, party_name, machine, mach_yards, operator_name, design_name, cloth_type, unit_type, stitches_per_pc, heads, qty_rem, qty_total, repeats_rem, repeats_total, total_stitches, cones_issued, status FROM floor_logs ORDER BY id DESC", fetch=True) or []

@st.cache_data(ttl=45)
def get_daily():
    return run_query("SELECT id, work_date, floor_job_id, party_name, machine, operator_name, design_name, repeats_done, qty_done, unit_type, stitches_done, fault_note FROM daily_work_logs ORDER BY work_date DESC, id DESC", fetch=True) or []

def parse_dst_bytes(raw_bytes, filename):
    clean_name = os.path.splitext(os.path.basename(filename))[0]
    dst_data = raw_bytes
    if filename.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            dst_files = [n for n in zf.namelist() if n.lower().endswith(".dst")]
            if not dst_files:
                return 0, clean_name
            clean_name = os.path.splitext(os.path.basename(dst_files[0]))[0]
            dst_data = zf.read(dst_files[0])
    body = dst_data[512:] if len(dst_data) > 512 else dst_data
    stitches = 0
    for i in range(0, len(body) - 2, 3):
        b2 = body[i + 2]
        if b2 == 0xF3:
            break
        if (b2 & 0xC3) == 0x03:
            stitches += 1
    return stitches, clean_name

# --- TWO-LEVEL LOGIN GATE ---
if "role" not in st.session_state:
    st.session_state.role = None

if not st.session_state.role:
    st.title("◆ NOBLE EMBROIDERY")
    with st.form("login_form"):
        pwd = st.text_input("Enter Password", type="password")
        if st.form_submit_button("Login", type="primary"):
            admin_pwd = st.secrets["ADMIN_PASSWORD"]
            staff_pwd = st.secrets["APP_PASSWORD"]
            if pwd == admin_pwd:
                st.session_state.role = "admin"
                st.rerun()
            elif pwd == staff_pwd:
                st.session_state.role = "staff"
                st.rerun()
            else:
                st.error("Incorrect password.")
    st.stop()

if "db_ready" not in st.session_state:
    init_db()
    st.session_state.db_ready = True

is_admin = st.session_state.role == "admin"
cfg = load_cfg()
now_str = lambda: datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

h_col1, h_col2 = st.columns([5, 1])
h_col1.markdown(f"## ◆ NOBLE EMBROIDERY {'(Owner Admin)' if is_admin else '(Staff)'}")
if h_col2.button("Logout"):
    st.session_state.role = None
    st.rerun()

run_jobs, tot_cones, raw_lots, rdy_lots = get_kpis()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Active Orders", f"{run_jobs} Running")
c2.metric("Total Cones", f"{tot_cones:,} Cones")
c3.metric("Raw Cloth Lots", f"{raw_lots} Lots")
c4.metric("Ready Stock", f"{rdy_lots} Lots")

pages = ["Machine Floor", "Daily Work Log", "Thread Stock", "Party Cloth & Ready Stock", "Operator Report"]
if is_admin:
    pages.append("Factory Settings")
page = st.radio("Menu", pages, horizontal=True, label_visibility="collapsed")
st.divider()
# --- PAGE 1: MACHINE FLOOR ---
if page == "Machine Floor":
    raw_rows = get_raw_cloth()
    th_rows = get_thread()
    job_rows = get_jobs()

    party_map = {}
    for r in raw_rows:
        if r[4] > 0:
            party_map.setdefault(r[1], []).append(r)
    th_map = {"No Deduct": None}
    for r in th_rows:
        th_map[f"{r[1]} {r[2]} ({r[5]})"] = r

    m_names = [f"{m['name']} ({m['yards']:g}y - {m['heads']}h)" for m in cfg["machines"]]
    sel_m_idx = st.selectbox("Select Machine", range(len(m_names)), format_func=lambda i: m_names[i], key="mf_mach")
    m = cfg["machines"][sel_m_idx]

    up_file = st.file_uploader("Upload .DST or .DST.ZIP (Optional)", type=["dst", "zip"], key="mf_file")
    dst_st, dst_name = 0, ""
    if up_file is not None:
        dst_st, dst_name = parse_dst_bytes(up_file.read(), up_file.name)
        st.success(f"Loaded: {dst_name} ({dst_st:,} stitches)")

    with st.form("start_order_form"):
        r1a, r1b, r1c, r1d = st.columns(4)
        party_in = r1a.text_input("Party Name", value=sorted(party_map.keys())[0] if party_map else "Walk-In")
        all_lots = ["Manual / No Deduct"] + [f"#{x[0]} {x[1]} - {x[2]} ({x[4]:g} {x[3]})" for x in raw_rows if x[4] > 0]
        sel_lot = r1b.selectbox("Party Cloth Lot", all_lots)
        des_in = r1c.text_input("Design Name", value=dst_name)
        st_in = r1d.number_input("Stitches / Piece", min_value=0, value=int(dst_st), step=100)

        r2a, r2b, r2c, r2d = st.columns(4)
        hd_in = r2a.number_input("Heads", min_value=1, value=int(m["heads"]))
        unit_in = r2b.selectbox("Unit", cfg["cloth_units"])
        default_qt = float(m["yards"]) if any(k in unit_in.lower() for k in ("yard", "yds", "gaz")) else float(m["heads"])
        qt_in = r2c.number_input("Order Qty", min_value=0.1, value=default_qt, step=1.0)
        rp_in = r2d.number_input("Repeats (0 = Auto)", min_value=0.0, value=0.0, step=0.5)

        r3a, r3b, r3c, r3d = st.columns(4)
        rpm_in = r3a.number_input("RPM", min_value=100, value=750, step=50)
        emb_in = r3b.selectbox("Emb Type", cfg["emb_types"])
        th_type_in = r3c.selectbox("Thread Type", cfg["thread_types"])
        att_in = r3d.selectbox("Attachment", cfg["attachments"])

        r4a, r4b, r4c = st.columns(3)
        cone_names = [c["name"] for c in cfg["cones"]]
        cn_in = r4a.selectbox("Cone Size", cone_names)
        sk_in = r4b.selectbox("Thread Shade Stock", list(th_map.keys()))
        op_in = r4c.text_input("Operator Name", value="Unassigned")

        submitted = st.form_submit_button("Start Order & Deduct Stock", type="primary")

    if submitted:
        is_yards = any(k in unit_in.lower() for k in ("yard", "yds", "gaz"))
        divisor = max(0.1, float(m["yards"])) if is_yards else float(hd_in)
        final_rp = round(qt_in / divisor, 2) if rp_in == 0 else rp_in
        tot_st = round(st_in * hd_in * final_rp)

        if not des_in.strip() or tot_st <= 0:
            st.warning("Enter a Design Name and Stitches > 0.")
        else:
            ratio = next((int(c["ratio"]) for c in cfg["cones"] if c["name"] == cn_in), 750000)
            exact_cn = tot_st / max(1, ratio)
            iss_cn = math.ceil(exact_cn)
            hrs, mins = divmod(round(((st_in * final_rp) / rpm_in) * 1.20), 60)
            now = now_str()

            sk_info = th_map.get(sk_in)
            sk_id, th_lbl = (sk_info[0], f"{sk_info[1]} {sk_info[2]}") if sk_info else (None, cn_in)
            rw_id, cl_name = None, cfg["cloth_types"][0]
            if sel_lot != "Manual / No Deduct":
                for x in raw_rows:
                    if f"#{x[0]} {x[1]} - {x[2]} ({x[4]:g} {x[3]})" == sel_lot:
                        rw_id, cl_name = x[0], x[2]
                        break

            if sk_id:
                run_query("UPDATE thread_stock SET qty_in_stock = GREATEST(0, qty_in_stock - %s), updated_at=%s WHERE id=%s", (iss_cn, now, sk_id))
            if rw_id:
                run_query("UPDATE raw_cloth_stock SET qty_avail = GREATEST(0, ROUND((qty_avail - %s)::numeric, 2)), updated_at=%s WHERE id=%s", (qt_in, now, rw_id))
            run_query("""INSERT INTO floor_logs (created_at, party_name, machine, mach_yards, operator_name, design_name,
                cloth_type, unit_type, emb_type, thread_type, attachment, stitches_per_pc, heads, qty_total, qty_rem,
                repeats_total, repeats_rem, total_stitches, stock_id, raw_cloth_id, thread_label, exact_cones, cones_issued, cones_returned, status)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0,%s)""",
                (now, party_in.strip() or "Walk-In", f"{m['name']} ({m['yards']:g}y)", m["yards"], op_in.strip() or "Unassigned",
                 des_in.strip(), cl_name, unit_in, emb_in, th_type_in, att_in, st_in, hd_in, qt_in, qt_in, final_rp, final_rp,
                 tot_st, sk_id, rw_id, th_lbl, round(exact_cn, 2), iss_cn, f"Active (~{hrs}h {mins}m)"))
            st.cache_data.clear()
            st.success(f"Started {des_in}: {final_rp:g} reps | {tot_st:,} stitches | {iss_cn} cones!")
            st.rerun()

    st.subheader("Machine Orders")
    if job_rows:
        df_jobs = pd.DataFrame(job_rows, columns=["ID", "Date", "Party", "Machine", "Yds", "Op", "Design", "Cloth", "Unit", "St/Pc", "Heads", "Qty Rem", "Qty Tot", "Rep Rem", "Rep Tot", "Total Stitches", "Cones", "Status"])
        st.dataframe(df_jobs[["ID", "Date", "Party", "Machine", "Design", "Cloth", "Qty Rem", "Qty Tot", "Unit", "Rep Rem", "Rep Tot", "Total Stitches", "Cones", "Status"]], use_container_width=True, hide_index=True)

        if is_admin:
            with st.form("del_job_form"):
                del_job_id = st.selectbox("Admin: Delete Order ID", df_jobs["ID"].tolist())
                if st.form_submit_button("Delete Order"):
                    run_query("DELETE FROM floor_logs WHERE id=%s", (int(del_job_id),))
                    st.cache_data.clear()
                    st.rerun()

# --- PAGE 2: DAILY WORK LOG ---
elif page == "Daily Work Log":
    job_rows = get_jobs()
    act_jobs = [r for r in job_rows if r[11] > 0 or r[13] > 0]
    if not act_jobs:
        st.info("No active machine jobs running right now.")
    else:
        job_labels = {f"Job #{j[0]} | {j[2]} - {j[3]} ({j[6]}) | Rem: {j[11]:g} {j[8]} / {j[13]:g} reps": j for j in act_jobs}
        with st.form("daily_work_form"):
            sel_j_lbl = st.selectbox("Select Active Machine Job", list(job_labels.keys()))
            d1, d2, d3, d4 = st.columns(4)
            dw_date = d1.date_input("Work Date", value=datetime.date.today()).strftime("%Y-%m-%d")
            dw_op = d2.text_input("Operator Name", value="")
            dw_reps = d3.number_input("Repeats Done", min_value=0.0, value=1.0, step=0.5)
            dw_qty = d4.number_input("Qty Done (0 = Auto)", min_value=0.0, value=0.0, step=1.0)
            dw_fault = st.text_input("Faults / Stoppage Note", value="No faults")
            log_sub = st.form_submit_button("Log Daily Work", type="primary")

        if log_sub:
            j = job_labels[sel_j_lbl]
            is_y = any(k in (j[8] or "").lower() for k in ("yard", "yds", "gaz"))
            mult = float(j[4] or 10.0) if is_y else float(j[10])
            q_done = min(float(j[11]), round(dw_reps * mult, 2)) if dw_qty == 0 else dw_qty
            r_done = round(q_done / max(0.1, mult), 2) if dw_reps == 0 else dw_reps
            st_done = round(j[9] * j[10] * r_done)
            new_q = max(0.0, round(float(j[11]) - q_done, 2))
            new_r = max(0.0, round(float(j[13]) - r_done, 2))
            status = "Completed" if (new_q == 0 and new_r == 0) else f"Active ({new_q:g} {j[8]} left)"
            op_final = dw_op.strip() or j[5]
            now = now_str()

            run_query("""INSERT INTO daily_work_logs (work_date, floor_job_id, party_name, machine, operator_name, design_name, repeats_done, qty_done, unit_type, stitches_done, fault_note)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (dw_date, j[0], j[2], j[3], op_final, j[6], r_done, q_done, j[8], st_done, dw_fault.strip() or "None"))
            run_query("UPDATE floor_logs SET qty_rem=%s, repeats_rem=%s, total_stitches=%s, status=%s WHERE id=%s",
                      (new_q, new_r, round(j[9] * j[10] * new_r), status, j[0]))
            if q_done > 0:
                ex = run_query("SELECT id FROM ready_stock WHERE party_name=%s AND design_name=%s AND cloth_type=%s AND unit_type=%s", (j[2], j[6], j[7], j[8]), fetch=True)
                if ex:
                    run_query("UPDATE ready_stock SET qty_ready = qty_ready + %s, updated_at=%s WHERE id=%s", (q_done, now, ex[0][0]))
                else:
                    run_query("INSERT INTO ready_stock (party_name, design_name, cloth_type, unit_type, qty_ready, updated_at) VALUES (%s,%s,%s,%s,%s,%s)",
                              (j[2], j[6], j[7], j[8], q_done, now))
            st.cache_data.clear()
            st.success(f"Logged {q_done:g} {j[8]} ({st_done:,} stitches)!")
            st.rerun()

    st.subheader("Daily Work History")
    dw_rows = get_daily()
    if dw_rows:
        df_dw = pd.DataFrame(dw_rows, columns=["ID", "Date", "Job #", "Party", "Machine", "Operator", "Design", "Reps Done", "Qty Done", "Unit", "Stitches Done", "Faults"])
        st.dataframe(df_dw, use_container_width=True, hide_index=True)

        if is_admin:
            with st.form("del_dw_form"):
                del_dw_id = st.selectbox("Admin: Delete Daily Log ID", df_dw["ID"].tolist())
                if st.form_submit_button("Delete Daily Log"):
                    run_query("DELETE FROM daily_work_logs WHERE id=%s", (int(del_dw_id),))
                    st.cache_data.clear()
                    st.rerun()

# --- PAGE 3: THREAD STOCK ---
elif page == "Thread Stock":
    with st.form("add_thread_form"):
        t1, t2, t3, t4, t5 = st.columns(5)
        s_code = t1.text_input("Shade Code")
        s_col = t2.text_input("Color Name")
        s_brd = t3.text_input("Brand")
        s_cn = t4.selectbox("Cone Type", [c["name"] for c in cfg["cones"]])
        s_qty = t5.number_input("Cones Qty", min_value=1, value=10)
        if st.form_submit_button("Add Thread Stock", type="primary") and s_code.strip():
            run_query("INSERT INTO thread_stock (shade_code, color_name, brand, cone_type, qty_in_stock, updated_at) VALUES (%s,%s,%s,%s,%s,%s)",
                      (s_code.strip(), s_col.strip(), s_brd.strip(), s_cn, int(s_qty), now_str()))
            st.cache_data.clear()
            st.rerun()

    th_rows = get_thread()
    if th_rows:
        df_th = pd.DataFrame(th_rows, columns=["ID", "Shade", "Color", "Brand", "Cone", "Available", "Updated"])
        st.dataframe(df_th, use_container_width=True, hide_index=True)

        if is_admin:
            st.divider()
            st.subheader("Admin: Edit or Delete Thread Stock")
            th_opts = {f"#{r[0]} | {r[1]} - {r[2]} ({r[5]} cones)": r for r in th_rows}
            sel_th_lbl = st.selectbox("Select Thread Lot", list(th_opts.keys()), key="adm_th_sel")
            cur_th = th_opts[sel_th_lbl]

            with st.form("edit_thread_form"):
                et1, et2, et3, et4 = st.columns(4)
                e_shade = et1.text_input("Shade Code", value=cur_th[1])
                e_color = et2.text_input("Color Name", value=cur_th[2])
                e_brand = et3.text_input("Brand", value=cur_th[3])
                e_tqty = et4.number_input("Cones Available", min_value=0, value=int(cur_th[5]))
                if st.form_submit_button("Update Thread Stock", type="primary"):
                    run_query("UPDATE thread_stock SET shade_code=%s, color_name=%s, brand=%s, qty_in_stock=%s, updated_at=%s WHERE id=%s",
                              (e_shade.strip(), e_color.strip(), e_brand.strip(), int(e_tqty), now_str(), cur_th[0]))
                    st.cache_data.clear()
                    st.rerun()

            if st.button("Delete Selected Thread Lot", key="btn_del_th"):
                run_query("DELETE FROM thread_stock WHERE id=%s", (cur_th[0],))
                st.cache_data.clear()
                st.rerun()

# --- PAGE 4: PARTY CLOTH & READY STOCK ---
elif page == "Party Cloth & Ready Stock":
    c_left, c_right = st.columns(2)
    with c_left:
        st.subheader("Party Raw Cloth Stock")
        with st.form("add_cloth_form"):
            rc_party = st.text_input("Party Name (Raw Cloth)")
            rc_type = st.selectbox("Cloth Type", cfg["cloth_types"])
            rc_qty = st.number_input("Raw Qty", min_value=0.1, value=100.0, step=5.0)
            rc_unit = st.selectbox("Cloth Unit", cfg["cloth_units"])
            if st.form_submit_button("Add Party Cloth", type="primary") and rc_party.strip():
                run_query("INSERT INTO raw_cloth_stock (party_name, cloth_type, unit_type, qty_avail, updated_at) VALUES (%s,%s,%s,%s,%s)",
                          (rc_party.strip(), rc_type, rc_unit, float(rc_qty), now_str()))
                st.cache_data.clear()
                st.rerun()

        raw_rows = get_raw_cloth()
        if raw_rows:
            df_rc = pd.DataFrame(raw_rows, columns=["ID", "Party", "Cloth", "Unit", "Available", "Updated"])
            st.dataframe(df_rc, use_container_width=True, hide_index=True)

            if is_admin:
                st.divider()
                st.subheader("Admin: Edit or Delete Raw Cloth")
                rc_opts = {f"#{r[0]} | {r[1]} - {r[2]} ({r[4]:g} {r[3]})": r for r in raw_rows}
                sel_rc_lbl = st.selectbox("Select Raw Cloth Lot", list(rc_opts.keys()), key="adm_rc_sel")
                cur_rc = rc_opts[sel_rc_lbl]

                with st.form("edit_rc_form"):
                    er1, er2, er3 = st.columns(3)
                    e_party = er1.text_input("Party Name", value=cur_rc[1])
                    e_cloth = er2.selectbox("Cloth Type", cfg["cloth_types"], index=cfg["cloth_types"].index(cur_rc[2]) if cur_rc[2] in cfg["cloth_types"] else 0)
                    e_rqty = er3.number_input("Qty Available", min_value=0.0, value=float(cur_rc[4]), step=1.0)
                    if st.form_submit_button("Update Raw Cloth", type="primary"):
                        run_query("UPDATE raw_cloth_stock SET party_name=%s, cloth_type=%s, qty_avail=%s, updated_at=%s WHERE id=%s",
                                  (e_party.strip(), e_cloth, float(e_rqty), now_str(), cur_rc[0]))
                        st.cache_data.clear()
                        st.rerun()

                if st.button("Delete Selected Raw Cloth Lot", key="btn_del_rc"):
                    run_query("DELETE FROM raw_cloth_stock WHERE id=%s", (cur_rc[0],))
                    st.cache_data.clear()
                    st.rerun()

    with c_right:
        st.subheader("Ready-to-Deliver Stock")
        rdy_rows = get_ready_stock()
        if rdy_rows:
            df_rd = pd.DataFrame(rdy_rows, columns=["ID", "Party", "Design", "Cloth", "Ready Qty", "Unit", "Updated"])
            st.dataframe(df_rd, use_container_width=True, hide_index=True)
            with st.form("deliver_form"):
                del_id = st.selectbox("Deliver Lot ID", df_rd["ID"].tolist())
                max_q = float(df_rd.loc[df_rd["ID"] == del_id, "Ready Qty"].values[0])
                del_q = st.number_input("Qty to Deliver", min_value=0.1, max_value=max_q, value=max_q)
                if st.form_submit_button("Confirm Delivery", type="primary"):
                    run_query("UPDATE ready_stock SET qty_ready = GREATEST(0, ROUND((qty_ready - %s)::numeric, 2)), updated_at=%s WHERE id=%s",
                              (float(del_q), now_str(), int(del_id)))
                    st.cache_data.clear()
                    st.rerun()
# --- PAGE 5: OPERATOR REPORT ---
elif page == "Operator Report":
    dw_rows = get_daily()
    job_rows = get_jobs()
    th_rows = get_thread()
    raw_rows = get_raw_cloth()
    rdy_rows = get_ready_stock()

    f1, f2, f3 = st.columns([2, 2, 2])
    mo_filter = f1.text_input("Report Month (YYYY-MM)", value=datetime.datetime.now().strftime("%Y-%m"), key="op_mo")
    mo_tag = mo_filter.strip()

    df_dw = pd.DataFrame(
        dw_rows,
        columns=["ID", "Date", "Job #", "Party", "Machine", "Operator", "Design", "Repeats", "Qty", "Unit", "Stitches", "Faults"],
    ) if dw_rows else pd.DataFrame(columns=["ID", "Date", "Job #", "Party", "Machine", "Operator", "Design", "Repeats", "Qty", "Unit", "Stitches", "Faults"])

    df_jobs = pd.DataFrame(
        job_rows,
        columns=["ID", "Date", "Party", "Machine", "Yds", "Op", "Design", "Cloth", "Unit", "St/Pc", "Heads", "Qty Rem", "Qty Tot", "Rep Rem", "Rep Tot", "Total Stitches", "Cones", "Status"],
    ) if job_rows else pd.DataFrame(columns=["ID", "Date", "Party", "Machine", "Yds", "Op", "Design", "Cloth", "Unit", "St/Pc", "Heads", "Qty Rem", "Qty Tot", "Rep Rem", "Rep Tot", "Total Stitches", "Cones", "Status"])

    op_opts = ["All Operators"] + (sorted(df_dw["Operator"].unique().tolist()) if not df_dw.empty else [])
    sel_op = f2.selectbox("Filter Operator", op_opts, key="op_filt")

    all_parties = sorted(set(df_dw["Party"].tolist() if not df_dw.empty else []) | set(df_jobs["Party"].tolist() if not df_jobs.empty else []))
    party_opts = ["All Parties"] + all_parties
    sel_party = f3.selectbox("Filter Party", party_opts, key="op_party")

    view_dw = df_dw.copy()
    view_jobs = df_jobs.copy()
    if mo_tag:
        if not view_dw.empty:
            view_dw = view_dw[view_dw["Date"].str.startswith(mo_tag)]
        if not view_jobs.empty:
            view_jobs = view_jobs[view_jobs["Date"].str.startswith(mo_tag)]
    if sel_op != "All Operators" and not view_dw.empty:
        view_dw = view_dw[view_dw["Operator"] == sel_op]
    if sel_party != "All Parties":
        if not view_dw.empty:
            view_dw = view_dw[view_dw["Party"] == sel_party]
        if not view_jobs.empty:
            view_jobs = view_jobs[view_jobs["Party"] == sel_party]

    # --- HEADLINE MONTHLY TOTALS (MADE + USED) ---
    made_stitches = int(view_dw["Stitches"].sum()) if not view_dw.empty else 0
    made_qty = float(view_dw["Qty"].sum()) if not view_dw.empty else 0.0
    used_cones = int(view_jobs["Cones"].sum()) if not view_jobs.empty else 0
    used_cloth = float(view_jobs["Qty Tot"].sum()) if not view_jobs.empty else 0.0

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Made: Monthly Stitches", f"{made_stitches:,}")
    k2.metric("Made: Qty Embroidered", f"{made_qty:g}")
    k3.metric("Used: Thread Cones Issued", f"{used_cones:,} Cones")
    k4.metric("Used: Cloth Issued to Floor", f"{used_cloth:g}")

    st.divider()
    st.subheader(f"1. Everything Made — Operator & Party Output ({mo_tag or 'All Time'})")
    if view_dw.empty:
        st.info("No completed daily production logged for this month/filter.")
    else:
        c_op, c_pt = st.columns(2)
        with c_op:
            st.markdown("**Operator Monthly Summary**")
            df_op_sum = (
                view_dw.groupby("Operator", as_index=False)
                .agg(
                    Days=("Date", "nunique"),
                    Repeats=("Repeats", "sum"),
                    Qty_Made=("Qty", "sum"),
                    Stitches=("Stitches", "sum"),
                )
                .sort_values("Stitches", ascending=False)
            )
            st.dataframe(df_op_sum, use_container_width=True, hide_index=True)

        with c_pt:
            st.markdown("**Party-Wise Production Made**")
            df_pt_sum = (
                view_dw.groupby(["Party", "Unit"], as_index=False)
                .agg(
                    Designs=("Design", lambda x: ", ".join(sorted(set(x)))),
                    Repeats=("Repeats", "sum"),
                    Qty_Made=("Qty", "sum"),
                    Stitches=("Stitches", "sum"),
                )
                .sort_values("Stitches", ascending=False)
            )
            st.dataframe(df_pt_sum, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader(f"2. Everything Used — Thread Cones & Cloth Consumed ({mo_tag or 'All Time'})")
    if view_jobs.empty:
        st.info("No machine orders started in this month/filter.")
    else:
        u1, u2 = st.columns(2)
        with u1:
            st.markdown("**Cloth & Thread Used by Party**")
            df_used_party = (
                view_jobs.groupby(["Party", "Cloth", "Unit"], as_index=False)
                .agg(
                    Orders=("ID", "count"),
                    Cloth_Used=("Qty Tot", "sum"),
                    Cones_Used=("Cones", "sum"),
                    Planned_Stitches=("Total Stitches", "sum"),
                )
                .sort_values("Cones_Used", ascending=False)
            )
            st.dataframe(df_used_party, use_container_width=True, hide_index=True)

        with u2:
            st.markdown("**Machine-Wise Usage & Load**")
            df_used_mach = (
                view_jobs.groupby("Machine", as_index=False)
                .agg(
                    Orders=("ID", "count"),
                    Repeats=("Rep Tot", "sum"),
                    Cones_Used=("Cones", "sum"),
                    Stitches=("Total Stitches", "sum"),
                )
                .sort_values("Stitches", ascending=False)
            )
            st.dataframe(df_used_mach, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("3. Current Closing Stock Balance")
    s1, s2, s3 = st.columns(3)
    s1.metric("Remaining Thread Cones", f"{sum(r[5] for r in th_rows):,} Cones")
    s2.metric("Remaining Party Raw Cloth", f"{sum(r[4] for r in raw_rows):g}")
    s3.metric("Ready-to-Deliver Stock", f"{sum(r[4] for r in rdy_rows):g}")

    # --- EXCEL / CSV DOWNLOADS ---
    dl1, dl2 = st.columns(2)
    tag = mo_tag or "all_time"
    if not view_dw.empty:
        dl1.download_button(
            "Download Everything Made (CSV / Excel)",
            data=view_dw.to_csv(index=False).encode("utf-8"),
            file_name=f"Noble_Monthly_Made_{tag}.csv",
            mime="text/csv",
            type="primary",
        )
    if not view_jobs.empty:
        dl2.download_button(
            "Download Everything Used (CSV / Excel)",
            data=view_jobs.to_csv(index=False).encode("utf-8"),
            file_name=f"Noble_Monthly_Used_{tag}.csv",
            mime="text/csv",
        )



# --- PAGE 6: FACTORY SETTINGS (ADMIN ONLY) ---
elif page == "Factory Settings" and is_admin:
    st.subheader("Edit or Delete Existing Machine")
    if cfg["machines"]:
        m_opts = [f"{i+1}. {m['name']} — {m['heads']} Heads — {m.get('yards', 10.0):g} Yards" for i, m in enumerate(cfg["machines"])]
        edit_idx = st.selectbox("Select Machine to Edit", range(len(m_opts)), format_func=lambda i: m_opts[i], key="edit_m_sel")
        cur_m = cfg["machines"][edit_idx]

        with st.form("edit_machine_form"):
            em1, em2, em3 = st.columns(3)
            en_name = em1.text_input("Edit Name", value=cur_m["name"])
            en_heads = em2.number_input("Edit Heads", min_value=1, value=int(cur_m["heads"]))
            en_yards = em3.number_input("Edit Size (Yards)", min_value=0.5, value=float(cur_m.get("yards", 10.0)), step=0.5)
            if st.form_submit_button("Save Changes", type="primary") and en_name.strip():
                cfg["machines"][edit_idx] = {"name": en_name.strip(), "heads": int(en_heads), "yards": float(en_yards)}
                save_cfg(cfg)
                st.rerun()

        if st.button("Delete Selected Machine", key="btn_del_m"):
            cfg["machines"].pop(edit_idx)
            save_cfg(cfg)
            st.rerun()

    st.divider()
    st.subheader("Add New Machine")
    with st.form("add_machine_form"):
        m1, m2, m3 = st.columns(3)
        nm = m1.text_input("Machine Name", value=f"Machine {len(cfg['machines']) + 1}")
        hd = m2.number_input("Heads", min_value=1, value=20)
        yd = m3.number_input("Size (Yards)", min_value=0.5, value=10.0, step=0.5)
        if st.form_submit_button("Add Machine") and nm.strip():
            cfg["machines"].append({"name": nm.strip(), "heads": int(hd), "yards": float(yd)})
            save_cfg(cfg)
            st.rerun()

    st.dataframe(pd.DataFrame(cfg["machines"]), use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Add or Remove Custom Dropdown Options")
    cat_labels = {
        "cloth_types": "Cloth Types",
        "cloth_units": "Cloth Units",
        "emb_types": "Embroidery Types",
        "thread_types": "Thread Types",
        "attachments": "Attachments / Sequence",
    }
    sel_cat = st.selectbox("Select Category", list(cat_labels.keys()), format_func=lambda k: cat_labels[k], key="cfg_cat_sel")

    c_add, c_del = st.columns(2)
    with c_add:
        with st.form("add_opt_form"):
            new_opt = st.text_input(f"New {cat_labels[sel_cat]} Name")
            if st.form_submit_button("Add Option", type="primary") and new_opt.strip():
                if new_opt.strip() not in cfg[sel_cat]:
                    cfg[sel_cat].append(new_opt.strip())
                    save_cfg(cfg)
                st.rerun()

    with c_del:
        if cfg[sel_cat]:
            with st.form("del_opt_form"):
                rem_opt = st.selectbox(f"Remove {cat_labels[sel_cat]}", cfg[sel_cat])
                if st.form_submit_button("Remove Selected Option") and len(cfg[sel_cat]) > 1:
                    cfg[sel_cat].remove(rem_opt)
                    save_cfg(cfg)
                    st.rerun()

   
