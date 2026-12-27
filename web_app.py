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

def get_conn():
    return psycopg2.connect(st.secrets["DATABASE_URL"])

def init_db():
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS app_config (id INT PRIMARY KEY, data TEXT NOT NULL)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS thread_stock (
            id SERIAL PRIMARY KEY, shade_code TEXT, color_name TEXT, brand TEXT,
            cone_type TEXT, qty_in_stock INT DEFAULT 0, updated_at TEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS raw_cloth_stock (
            id SERIAL PRIMARY KEY, party_name TEXT, cloth_type TEXT,
            unit_type TEXT, qty_avail DOUBLE PRECISION DEFAULT 0, updated_at TEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS ready_stock (
            id SERIAL PRIMARY KEY, party_name TEXT, design_name TEXT, cloth_type TEXT,
            unit_type TEXT, qty_ready DOUBLE PRECISION DEFAULT 0, updated_at TEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS floor_logs (
            id SERIAL PRIMARY KEY, created_at TEXT, party_name TEXT, machine TEXT,
            mach_yards DOUBLE PRECISION, operator_name TEXT, design_name TEXT,
            cloth_type TEXT, unit_type TEXT, emb_type TEXT, thread_type TEXT, attachment TEXT,
            stitches_per_pc INT, heads INT, qty_total DOUBLE PRECISION, qty_rem DOUBLE PRECISION,
            repeats_total DOUBLE PRECISION, repeats_rem DOUBLE PRECISION, total_stitches BIGINT,
            stock_id INT, raw_cloth_id INT, thread_label TEXT, exact_cones DOUBLE PRECISION,
            cones_issued INT, cones_returned INT DEFAULT 0, status TEXT)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS daily_work_logs (
            id SERIAL PRIMARY KEY, work_date TEXT, floor_job_id INT, party_name TEXT,
            machine TEXT, operator_name TEXT, design_name TEXT, repeats_done DOUBLE PRECISION,
            qty_done DOUBLE PRECISION, unit_type TEXT, stitches_done BIGINT, fault_note TEXT)""")
        cur.execute("SELECT data FROM app_config WHERE id=1")
        if not cur.fetchone():
            cur.execute("INSERT INTO app_config (id, data) VALUES (1, %s)", (json.dumps(DEFAULT_CFG),))

def load_cfg():
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT data FROM app_config WHERE id=1")
        row = cur.fetchone()
        return json.loads(row[0]) if row else DEFAULT_CFG

def save_cfg(cfg):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("UPDATE app_config SET data=%s WHERE id=1", (json.dumps(cfg),))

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
        b0, b1, b2 = body[i], body[i + 1], body[i + 2]
        if b2 == 0xF3:
            break
        if (b2 & 0xC3) == 0x03:
            stitches += 1
    return stitches, clean_name

# --- PASSWORD GATE ---
if "auth" not in st.session_state:
    st.session_state.auth = False

if not st.session_state.auth:
    st.title("◆ NOBLE EMBROIDERY — Factory Login")
    pwd = st.text_input("Enter Factory Password", type="password")
    if st.button("Login", type="primary"):
        if pwd == st.secrets.get("APP_PASSWORD", "noble123"):
            st.session_state.auth = True
            st.rerun()
        else:
            st.error("Incorrect password.")
    st.stop()

init_db()
cfg = load_cfg()
now_str = lambda: datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

st.markdown("## ◆ NOBLE EMBROIDERY — Online Suite")

with get_conn() as conn, conn.cursor() as cur:
    cur.execute("SELECT COUNT(*) FROM floor_logs WHERE qty_rem > 0 OR repeats_rem > 0")
    run_jobs = cur.fetchone()[0]
    cur.execute("SELECT COALESCE(SUM(qty_in_stock), 0) FROM thread_stock")
    tot_cones = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM raw_cloth_stock WHERE qty_avail > 0")
    raw_lots = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM ready_stock WHERE qty_ready > 0")
    rdy_lots = cur.fetchone()[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Active Orders", f"{run_jobs} Running")
c2.metric("Total Cones", f"{tot_cones:,} Cones")
c3.metric("Raw Cloth Lots", f"{raw_lots} Lots")
c4.metric("Ready Stock", f"{rdy_lots} Lots")

tabs = st.tabs(["Machine Floor", "Daily Work Log", "Thread Stock", "Party Cloth & Ready Stock", "Operator Report", "Factory Settings"])
# --- TAB 1: MACHINE FLOOR ---
with tabs[0]:
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, party_name, cloth_type, unit_type, qty_avail FROM raw_cloth_stock WHERE qty_avail > 0 ORDER BY party_name, id DESC")
        raw_rows = cur.fetchall()
        cur.execute("SELECT id, shade_code, color_name, qty_in_stock FROM thread_stock ORDER BY shade_code")
        th_rows = cur.fetchall()

    party_map = {}
    for r in raw_rows:
        party_map.setdefault(r[1], []).append(r)
    th_map = {"No Deduct": None}
    for r in th_rows:
        th_map[f"{r[1]} {r[2]} ({r[3]})"] = r

    m_names = [f"{m['name']} ({m['yards']:g}y - {m['heads']}h)" for m in cfg["machines"]]
    sel_m_idx = st.selectbox("Select Machine", range(len(m_names)), format_func=lambda i: m_names[i])
    m = cfg["machines"][sel_m_idx]

    col_f1, col_f2 = st.columns([1, 2])
    up_file = col_f1.file_uploader("Upload .DST or .DST.ZIP (Optional)", type=["dst", "zip"])
    dst_st, dst_name = 0, ""
    if up_file is not None:
        dst_st, dst_name = parse_dst_bytes(up_file.read(), up_file.name)
        col_f2.success(f"Loaded: {dst_name} ({dst_st:,} stitches)")

    r1a, r1b, r1c, r1d = st.columns(4)
    party_in = r1a.text_input("Party Name", value=sorted(party_map.keys())[0] if party_map else "Walk-In")
    lots = party_map.get(party_in.strip(), [])
    lot_opts = ["Manual / No Deduct"] + [f"#{x[0]} {x[2]} ({x[4]:g} {x[3]})" for x in lots]
    sel_lot = r1b.selectbox("Party Cloth Lot", lot_opts)
    des_in = r1c.text_input("Design Name", value=dst_name)
    st_in = r1d.number_input("Stitches / Piece", min_value=0, value=int(dst_st), step=100)

    r2a, r2b, r2c, r2d = st.columns(4)
    hd_in = r2a.number_input("Heads", min_value=1, value=int(m["heads"]))
    unit_in = r2b.selectbox("Unit", cfg["cloth_units"])
    default_qt = float(m["yards"]) if any(k in unit_in.lower() for k in ("yard", "yds", "gaz")) else float(m["heads"])
    qt_in = r2c.number_input("Order Qty", min_value=0.1, value=default_qt, step=1.0)
    is_yards = any(k in unit_in.lower() for k in ("yard", "yds", "gaz"))
    divisor = max(0.1, float(m["yards"])) if is_yards else float(hd_in)
    rp_in = r2d.number_input("Repeats (Auto)", min_value=0.01, value=max(0.01, round(qt_in / divisor, 2)), step=0.5)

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

    tot_st = round(st_in * hd_in * rp_in)
    ratio = next((int(c["ratio"]) for c in cfg["cones"] if c["name"] == cn_in), 750000)
    exact_cn = tot_st / max(1, ratio)
    iss_cn = math.ceil(exact_cn) if tot_st > 0 else 0
    hrs, mins = divmod(round(((st_in * rp_in) / rpm_in) * 1.20) if st_in > 0 else 0, 60)

    st.info(f"**Total Stitches:** {tot_st:,}  |  **Cones Needed:** {iss_cn} ({exact_cn:.2f} exact)  |  **Est. Time:** {hrs}h {mins}m")

    if st.button("Start Order & Deduct Stock", type="primary"):
        if not des_in.strip() or tot_st <= 0:
            st.warning("Enter a Design Name and Stitches > 0.")
        else:
            now = now_str()
            sk_info = th_map.get(sk_in)
            sk_id, th_lbl = (sk_info[0], f"{sk_info[1]} {sk_info[2]}") if sk_info else (None, cn_in)
            rw_id, cl_name = None, cfg["cloth_types"][0]
            if sel_lot != "Manual / No Deduct":
                for x in lots:
                    if f"#{x[0]} {x[2]} ({x[4]:g} {x[3]})" == sel_lot:
                        rw_id, cl_name = x[0], x[2]
                        break
            with get_conn() as conn, conn.cursor() as cur:
                if sk_id:
                    cur.execute("UPDATE thread_stock SET qty_in_stock = GREATEST(0, qty_in_stock - %s), updated_at=%s WHERE id=%s", (iss_cn, now, sk_id))
                if rw_id:
                    cur.execute("UPDATE raw_cloth_stock SET qty_avail = GREATEST(0, ROUND((qty_avail - %s)::numeric, 2)), updated_at=%s WHERE id=%s", (qt_in, now, rw_id))
                cur.execute("""INSERT INTO floor_logs (created_at, party_name, machine, mach_yards, operator_name, design_name,
                    cloth_type, unit_type, emb_type, thread_type, attachment, stitches_per_pc, heads, qty_total, qty_rem,
                    repeats_total, repeats_rem, total_stitches, stock_id, raw_cloth_id, thread_label, exact_cones, cones_issued, cones_returned, status)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0,%s)""",
                    (now, party_in.strip() or "Walk-In", f"{m['name']} ({m['yards']:g}y)", m["yards"], op_in.strip() or "Unassigned",
                     des_in.strip(), cl_name, unit_in, emb_in, th_type_in, att_in, st_in, hd_in, qt_in, qt_in, rp_in, rp_in,
                     tot_st, sk_id, rw_id, th_lbl, round(exact_cn, 2), iss_cn, f"Active (~{hrs}h {mins}m)"))
            st.success("Order started!")
            st.rerun()

    st.subheader("Active & Completed Orders")
    with get_conn() as conn:
        df_jobs = pd.read_sql("SELECT id, created_at, party_name, machine, design_name, cloth_type, qty_rem, qty_total, unit_type, repeats_rem, repeats_total, total_stitches, cones_issued, status FROM floor_logs ORDER BY id DESC", conn)
    st.dataframe(df_jobs, use_container_width=True, hide_index=True)

# --- TAB 2: DAILY WORK LOG ---
with tabs[1]:
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, party_name, machine, mach_yards, operator_name, design_name, cloth_type, unit_type, stitches_per_pc, heads, qty_rem, repeats_rem FROM floor_logs WHERE qty_rem > 0 OR repeats_rem > 0 ORDER BY id DESC")
        act_jobs = cur.fetchall()

    if not act_jobs:
        st.info("No active machine jobs running right now.")
    else:
        job_labels = {f"Job #{j[0]} | {j[1]} - {j[2]} ({j[5]}) | Rem: {j[10]:g} {j[7]} / {j[11]:g} reps": j for j in act_jobs}
        sel_j_lbl = st.selectbox("Select Active Machine Job", list(job_labels.keys()))
        j = job_labels[sel_j_lbl]

        d1, d2, d3, d4 = st.columns(4)
        dw_date = d1.date_input("Work Date", value=datetime.date.today()).strftime("%Y-%m-%d")
        dw_op = d2.text_input("Operator Name", value=j[4])
        dw_reps = d3.number_input("Repeats Done", min_value=0.0, value=1.0, step=0.5)
        dw_qty = d4.number_input("Qty Done (0 = Auto)", min_value=0.0, value=0.0, step=1.0)
        dw_fault = st.text_input("Faults / Stoppage Note", value="No faults")

        if st.button("Log Daily Work", type="primary"):
            is_y = any(k in (j[7] or "").lower() for k in ("yard", "yds", "gaz"))
            mult = float(j[3] or 10.0) if is_y else float(j[9])
            q_done = min(float(j[10]), round(dw_reps * mult, 2)) if dw_qty == 0 else dw_qty
            r_done = round(q_done / max(0.1, mult), 2) if dw_reps == 0 else dw_reps
            st_done = round(j[8] * j[9] * r_done)
            new_q = max(0.0, round(float(j[10]) - q_done, 2))
            new_r = max(0.0, round(float(j[11]) - r_done, 2))
            status = "Completed" if (new_q == 0 and new_r == 0) else f"Active ({new_q:g} {j[7]} left)"
            now = now_str()

            with get_conn() as conn, conn.cursor() as cur:
                cur.execute("""INSERT INTO daily_work_logs (work_date, floor_job_id, party_name, machine, operator_name, design_name, repeats_done, qty_done, unit_type, stitches_done, fault_note)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (dw_date, j[0], j[1], j[2], dw_op.strip() or j[4], j[5], r_done, q_done, j[7], st_done, dw_fault.strip() or "None"))
                cur.execute("UPDATE floor_logs SET qty_rem=%s, repeats_rem=%s, total_stitches=%s, status=%s WHERE id=%s",
                            (new_q, new_r, round(j[8] * j[9] * new_r), status, j[0]))
                if q_done > 0:
                    cur.execute("SELECT id FROM ready_stock WHERE party_name=%s AND design_name=%s AND cloth_type=%s AND unit_type=%s", (j[1], j[5], j[6], j[7]))
                    ex = cur.fetchone()
                    if ex:
                        cur.execute("UPDATE ready_stock SET qty_ready = qty_ready + %s, updated_at=%s WHERE id=%s", (q_done, now, ex[0]))
                    else:
                        cur.execute("INSERT INTO ready_stock (party_name, design_name, cloth_type, unit_type, qty_ready, updated_at) VALUES (%s,%s,%s,%s,%s,%s)",
                                    (j[1], j[5], j[6], j[7], q_done, now))
            st.success(f"Logged {q_done:g} {j[7]} ({st_done:,} stitches)!")
            st.rerun()

    st.subheader("Daily Work History")
    with get_conn() as conn:
        df_dw = pd.read_sql("SELECT id, work_date, floor_job_id, party_name, machine, operator_name, design_name, repeats_done, qty_done, unit_type, stitches_done, fault_note FROM daily_work_logs ORDER BY work_date DESC, id DESC", conn)
    st.dataframe(df_dw, use_container_width=True, hide_index=True)

# --- TAB 3: THREAD STOCK ---
with tabs[2]:
    t1, t2, t3, t4, t5 = st.columns(5)
    s_code = t1.text_input("Shade Code")
    s_col = t2.text_input("Color Name")
    s_brd = t3.text_input("Brand")
    s_cn = t4.selectbox("Cone Type", [c["name"] for c in cfg["cones"]])
    s_qty = t5.number_input("Cones Qty", min_value=1, value=10)
    if st.button("Add Thread Stock", type="primary"):
        if s_code.strip():
            with get_conn() as conn, conn.cursor() as cur:
                cur.execute("INSERT INTO thread_stock (shade_code, color_name, brand, cone_type, qty_in_stock, updated_at) VALUES (%s,%s,%s,%s,%s,%s)",
                            (s_code.strip(), s_col.strip(), s_brd.strip(), s_cn, int(s_qty), now_str()))
            st.rerun()
    with get_conn() as conn:
        df_th = pd.read_sql("SELECT id, shade_code, color_name, brand, cone_type, qty_in_stock, updated_at FROM thread_stock ORDER BY shade_code", conn)
    st.dataframe(df_th, use_container_width=True, hide_index=True)

# --- TAB 4: PARTY CLOTH & READY STOCK ---
with tabs[3]:
    c_left, c_right = st.columns(2)
    with c_left:
        st.subheader("Party Raw Cloth Stock")
        rc_party = st.text_input("Party Name (Raw Cloth)")
        rc_type = st.selectbox("Cloth Type", cfg["cloth_types"])
        rc_qty = st.number_input("Raw Qty", min_value=0.1, value=100.0, step=5.0)
        rc_unit = st.selectbox("Cloth Unit", cfg["cloth_units"])
        if st.button("Add Party Cloth", type="primary"):
            if rc_party.strip():
                with get_conn() as conn, conn.cursor() as cur:
                    cur.execute("INSERT INTO raw_cloth_stock (party_name, cloth_type, unit_type, qty_avail, updated_at) VALUES (%s,%s,%s,%s,%s)",
                                (rc_party.strip(), rc_type, rc_unit, float(rc_qty), now_str()))
                st.rerun()
        with get_conn() as conn:
            df_rc = pd.read_sql("SELECT id, party_name, cloth_type, qty_avail, unit_type, updated_at FROM raw_cloth_stock ORDER BY party_name, id DESC", conn)
        st.dataframe(df_rc, use_container_width=True, hide_index=True)

    with c_right:
        st.subheader("Ready-to-Deliver Stock")
        with get_conn() as conn:
            df_rd = pd.read_sql("SELECT id, party_name, design_name, cloth_type, qty_ready, unit_type, updated_at FROM ready_stock WHERE qty_ready > 0 ORDER BY id DESC", conn)
        st.dataframe(df_rd, use_container_width=True, hide_index=True)
        if not df_rd.empty:
            del_id = st.selectbox("Deliver Lot ID", df_rd["id"].tolist())
            max_q = float(df_rd.loc[df_rd["id"] == del_id, "qty_ready"].values[0])
            del_q = st.number_input("Qty to Deliver", min_value=0.1, max_value=max_q, value=max_q)
            if st.button("Confirm Delivery"):
                with get_conn() as conn, conn.cursor() as cur:
                    cur.execute("UPDATE ready_stock SET qty_ready = GREATEST(0, ROUND((qty_ready - %s)::numeric, 2)), updated_at=%s WHERE id=%s",
                                (float(del_q), now_str(), int(del_id)))
                st.rerun()

# --- TAB 5: OPERATOR REPORT ---
with tabs[4]:
    with get_conn() as conn:
        df_op = pd.read_sql("""SELECT work_date AS "Date", operator_name AS "Operator",
            STRING_AGG(DISTINCT machine, ', ') AS "Machines", STRING_AGG(DISTINCT design_name, ', ') AS "Designs",
            SUM(repeats_done) AS "Repeats", SUM(qty_done) AS "Qty", SUM(stitches_done) AS "Stitches"
            FROM daily_work_logs GROUP BY work_date, operator_name ORDER BY work_date DESC""", conn)
    if not df_op.empty:
        op_opts = ["All Operators"] + sorted(df_op["Operator"].unique().tolist())
        sel_op = st.selectbox("Filter Operator", op_opts)
        mo_filter = st.text_input("Filter Month (YYYY-MM)", value=datetime.datetime.now().strftime("%Y-%m"))
        view_df = df_op.copy()
        if sel_op != "All Operators":
            view_df = view_df[view_df["Operator"] == sel_op]
        if mo_filter.strip():
            view_df = view_df[view_df["Date"].str.startswith(mo_filter.strip())]
        st.success(f"**Total Stitches:** {int(view_df['Stitches'].sum()):,}  |  **Total Repeats:** {view_df['Repeats'].sum():g}  |  **Total Qty:** {view_df['Qty'].sum():g}")
        st.dataframe(view_df, use_container_width=True, hide_index=True)
    else:
        st.info("No operator logs recorded yet.")

# --- TAB 6: FACTORY SETTINGS ---
with tabs[5]:
    st.subheader("Edit or Delete Existing Machine")
    if cfg["machines"]:
        m_opts = [f"{i+1}. {m['name']} — {m['heads']} Heads — {m.get('yards', 10.0):g} Yards" for i, m in enumerate(cfg["machines"])]
        edit_idx = st.selectbox("Select Machine to Edit", range(len(m_opts)), format_func=lambda i: m_opts[i], key="edit_m_sel")
        cur_m = cfg["machines"][edit_idx]

        em1, em2, em3 = st.columns(3)
        en_name = em1.text_input("Edit Name", value=cur_m["name"], key=f"en_{edit_idx}")
        en_heads = em2.number_input("Edit Heads", min_value=1, value=int(cur_m["heads"]), key=f"eh_{edit_idx}")
        en_yards = em3.number_input("Edit Size (Yards)", min_value=0.5, value=float(cur_m.get("yards", 10.0)), step=0.5, key=f"ey_{edit_idx}")

        b_save, b_del = st.columns([1, 1])
        if b_save.button("Save Changes", type="primary", key="btn_save_m"):
            if en_name.strip():
                cfg["machines"][edit_idx] = {"name": en_name.strip(), "heads": int(en_heads), "yards": float(en_yards)}
                save_cfg(cfg)
                st.success("Machine updated!")
                st.rerun()
        if b_del.button("Delete Selected Machine", key="btn_del_m"):
            cfg["machines"].pop(edit_idx)
            save_cfg(cfg)
            st.warning("Machine deleted.")
            st.rerun()

    st.divider()
    st.subheader("Add New Machine")
    m1, m2, m3 = st.columns(3)
    nm = m1.text_input("Machine Name", value=f"Machine {len(cfg['machines']) + 1}", key="cfg_name")
    hd = m2.number_input("Heads", min_value=1, value=20, key="cfg_heads")
    yd = m3.number_input("Size (Yards)", min_value=0.5, value=10.0, step=0.5, key="cfg_yards")
    if st.button("Add Machine", key="btn_add_m"):
        if nm.strip():
            cfg["machines"].append({"name": nm.strip(), "heads": int(hd), "yards": float(yd)})
            save_cfg(cfg)
            st.success("Machine added!")
            st.rerun()

    st.dataframe(pd.DataFrame(cfg["machines"]), use_container_width=True, hide_index=True)

