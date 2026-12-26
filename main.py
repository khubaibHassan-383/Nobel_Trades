import datetime, math, os, sqlite3, sys, tkinter as tk
from tkinter import filedialog, messagebox, ttk
import config_db as db

BG_APP, BG_CARD, NAVY_DARK, NAVY_MED, GOLD_ACCENT = "#f1f5f9", "#ffffff", "#0b2545", "#134074", "#d4af37"
TEXT_MAIN, TEXT_MUTED, BORDER_LIGHT = "#0f172a", "#64748b", "#cbd5e1"
GREEN_BTN, RED_BTN, BLUE_BTN = "#15803d", "#b91c1c", "#1d4ed8"

class ScrollableTab(ttk.Frame):
    def __init__(self, parent, padding=8):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, bg=BG_APP, highlightthickness=0)
        self.v_scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.h_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.inner = ttk.Frame(self.canvas, padding=padding)

        self.win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.v_scroll.set, xscrollcommand=self.h_scroll.set)

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.v_scroll.grid(row=0, column=1, sticky="ns")
        self.h_scroll.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", lambda _e: self._bind_wheel(True))
        self.canvas.bind("<Leave>", lambda _e: self._bind_wheel(False))

    def _on_canvas_configure(self, event):
        req_w = max(event.width, self.inner.winfo_reqwidth())
        req_h = max(event.height, self.inner.winfo_reqheight())
        self.canvas.itemconfigure(self.win_id, width=req_w, height=req_h)

    def _bind_wheel(self, bind):
        if bind:
            self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))
            self.canvas.bind_all("<Shift-MouseWheel>", lambda e: self.canvas.xview_scroll(int(-1 * (e.delta / 120)), "units"))
        else:
            self.canvas.unbind_all("<MouseWheel>")
            self.canvas.unbind_all("<Shift-MouseWheel>")

class NobleFloorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("NOBLE EMBROIDERY")
        self.root.geometry("1200x700")
        self.root.configure(bg=BG_APP)
        base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        png_path = os.path.join(base_dir, "logo.png")
        if os.path.exists(png_path):
            self._icon_img = tk.PhotoImage(file=png_path)
            self.root.iconphoto(True, self._icon_img)

        self.cfg = db.load_config()
        self.rows_ui, self.thread_map, self.party_cloth_map, self.active_job_map = [], {}, {}, {}

        self.apply_executive_theme()
        self.build_header_and_kpis()

        self.nb = ttk.Notebook(root)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(4, 10))

        self.tab_floor_wrap = ScrollableTab(self.nb, padding=8)
        self.tab_daily_wrap = ScrollableTab(self.nb, padding=8)
        self.tab_thread_wrap = ScrollableTab(self.nb, padding=8)
        self.tab_cloth_wrap = ScrollableTab(self.nb, padding=8)
        self.tab_op_wrap = ScrollableTab(self.nb, padding=8)
        self.tab_cfg_wrap = ScrollableTab(self.nb, padding=8)

        self.t_floor = self.tab_floor_wrap.inner
        self.t_daily = self.tab_daily_wrap.inner
        self.t_thread = self.tab_thread_wrap.inner
        self.t_cloth = self.tab_cloth_wrap.inner
        self.t_op = self.tab_op_wrap.inner
        self.t_cfg = self.tab_cfg_wrap.inner

        self.nb.add(self.tab_floor_wrap, text="  Machine Floor  ")
        self.nb.add(self.tab_daily_wrap, text="  Daily Work Log  ")
        self.nb.add(self.tab_thread_wrap, text="  Thread Stock  ")
        self.nb.add(self.tab_cloth_wrap, text="  Party Cloth & Ready Stock  ")
        self.nb.add(self.tab_op_wrap, text="  Operator Report  ")
        self.nb.add(self.tab_cfg_wrap, text="  Factory Settings  ")

        self.build_floor_tab()
        self.build_daily_tab()
        self.build_thread_tab()
        self.build_cloth_tab()
        self.build_op_tab()
        self.build_cfg_tab()
        self.reload_all()
        self.tick_clock()

    def apply_executive_theme(self):
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure(".", font=("Segoe UI", 9), background=BG_APP, foreground=TEXT_MAIN)
        s.configure("TFrame", background=BG_APP)
        s.configure("TLabelframe", background=BG_CARD, bordercolor=BORDER_LIGHT, relief="solid", borderwidth=1)
        s.configure("TLabelframe.Label", background=BG_CARD, foreground=NAVY_DARK, font=("Segoe UI", 10, "bold"))
        s.configure("TLabel", background=BG_CARD, foreground=TEXT_MAIN)
        s.configure("TEntry", fieldbackground="#f8fafc", bordercolor=BORDER_LIGHT, padding=3)
        s.configure("TCombobox", fieldbackground="#f8fafc", background="#e2e8f0", bordercolor=BORDER_LIGHT, padding=3)
        s.map("TCombobox", fieldbackground=[("readonly", "#f8fafc")], selectbackground=[("readonly", "#dbeafe")], selectforeground=[("readonly", NAVY_DARK)])
        s.configure("TNotebook", background=BG_APP, borderwidth=0)
        s.configure("TNotebook.Tab", padding=[12, 7], font=("Segoe UI", 9, "bold"), background="#dce4ee", foreground="#334155")
        s.map("TNotebook.Tab", background=[("selected", NAVY_DARK)], foreground=[("selected", "#ffffff")])
        s.configure("TButton", padding=[9, 5], font=("Segoe UI", 8, "bold"), background=NAVY_MED, foreground="#ffffff", borderwidth=0)
        s.map("TButton", background=[("active", BLUE_BTN)])
        s.configure("Success.TButton", padding=[9, 5], font=("Segoe UI", 8, "bold"), background=GREEN_BTN, foreground="#ffffff", borderwidth=0)
        s.map("Success.TButton", background=[("active", "#166534")])
        s.configure("Danger.TButton", padding=[9, 5], font=("Segoe UI", 8, "bold"), background=RED_BTN, foreground="#ffffff", borderwidth=0)
        s.map("Danger.TButton", background=[("active", "#991b1b")])
        s.configure("Treeview", rowheight=26, font=("Segoe UI", 9), background=BG_CARD, fieldbackground=BG_CARD, bordercolor=BORDER_LIGHT, borderwidth=1)
        s.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background=NAVY_DARK, foreground="#ffffff", relief="flat", padding=4)
        s.map("Treeview", background=[("selected", "#dbeafe")], foreground=[("selected", NAVY_DARK)])

    def build_header_and_kpis(self):
        top = tk.Frame(self.root, bg=NAVY_DARK, height=50)
        top.pack(fill="x"); top.pack_propagate(False)
        tk.Label(top, text="NOBLE EMBROIDERY", bg=NAVY_DARK, fg="#ffffff", font=("Segoe UI", 14, "bold")).pack(side="left", padx=16)
        self.lbl_clock = tk.Label(top, text="", bg=NAVY_DARK, fg="#e2e8f0", font=("Segoe UI", 9, "bold"))
        self.lbl_clock.pack(side="right", padx=16)
        tk.Frame(self.root, bg=GOLD_ACCENT, height=3).pack(fill="x")

        kpi_bar = tk.Frame(self.root, bg=BG_APP); kpi_bar.pack(fill="x", padx=10, pady=(8, 2))
        self.var_kpi_jobs, self.var_kpi_cones = tk.StringVar(value="0"), tk.StringVar(value="0")
        self.var_kpi_raw, self.var_kpi_ready = tk.StringVar(value="0 Lots"), tk.StringVar(value="0 Items")
        cards = [("ACTIVE ORDERS", self.var_kpi_jobs, "#1d4ed8"), ("TOTAL CONES", self.var_kpi_cones, "#15803d"), ("RAW CLOTH LOTS", self.var_kpi_raw, "#b45309"), ("READY STOCK", self.var_kpi_ready, "#0f766e")]
        for idx, (title, var, accent) in enumerate(cards):
            card = tk.Frame(kpi_bar, bg=BG_CARD, highlightbackground=BORDER_LIGHT, highlightthickness=1)
            card.pack(side="left", fill="x", expand=True, padx=(0 if idx == 0 else 5, 0 if idx == 3 else 5))
            tk.Frame(card, bg=accent, height=3).pack(fill="x")
            tk.Label(card, text=title, bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=10, pady=(4, 0))
            tk.Label(card, textvariable=var, bg=BG_CARD, fg=TEXT_MAIN, font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=10, pady=(0, 5))

    def tick_clock(self):
        self.lbl_clock.config(text=datetime.datetime.now().strftime("%A, %d %b %Y  |  %I:%M:%S %p"))
        self.root.after(1000, self.tick_clock)

    def refresh_kpis(self):
        with sqlite3.connect(db.DB_FILE) as conn:
            self.var_kpi_jobs.set(f"{conn.execute('SELECT COUNT(*) FROM floor_logs WHERE qty_rem > 0 OR repeats_rem > 0').fetchone()[0]} Running")
            self.var_kpi_cones.set(f"{conn.execute('SELECT COALESCE(SUM(qty_in_stock), 0) FROM thread_stock').fetchone()[0]:,} Cones")
            self.var_kpi_raw.set(f"{conn.execute('SELECT COUNT(*) FROM raw_cloth_stock WHERE qty_avail > 0').fetchone()[0]} Active Lots")
            self.var_kpi_ready.set(f"{conn.execute('SELECT COUNT(*) FROM ready_stock WHERE qty_ready > 0').fetchone()[0]} Ready Lots")

    def style_tree_rows(self, tree):
        tree.tag_configure("odd", background="#ffffff"); tree.tag_configure("even", background="#f8fafc"); tree.tag_configure("done", background="#dcfce7", foreground="#14532d")
        for idx, item in enumerate(tree.get_children()):
            vals = tree.item(item, "values")
            tree.item(item, tags=("done",) if (vals and str(vals[-1]).startswith("Completed")) else ("even" if idx % 2 else "odd",))

    def reload_all(self):
        self.reload_all_stock(); self.reload_logs(); self.reload_daily_work(); self.reload_op_stats(); self.refresh_kpis()

    def toggle_check(self, tree, event):
        if tree.identify_column(event.x) == "#1":
            item = tree.identify_row(event.y)
            if item:
                vals = list(tree.item(item, "values")); vals[0] = "☑" if vals[0] == "☐" else "☐"; tree.item(item, values=vals)

    def check_all(self, tree, state=True):
        mark = "☑" if state else "☐"
        for item in tree.get_children():
            vals = list(tree.item(item, "values")); vals[0] = mark; tree.item(item, values=vals)

    def get_checked_ids(self, tree):
        return [tree.item(i, "values")[1] for i in tree.get_children() if tree.item(i, "values") and tree.item(i, "values")[0] == "☑"]

    def attach_tree_scrollbars(self, parent, tree):
        vsb = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

    def build_floor_tab(self):
        top = ttk.LabelFrame(self.t_floor, text="Machines", padding=8)
        top.pack(fill="x", pady=(0, 8))

        canvas_wrap = tk.Frame(top, bg=BG_CARD)
        canvas_wrap.pack(fill="x")
        self.m_canvas = tk.Canvas(canvas_wrap, bg=BG_CARD, height=225, highlightthickness=0)
        v_scroll = ttk.Scrollbar(canvas_wrap, orient="vertical", command=self.m_canvas.yview)
        h_scroll = ttk.Scrollbar(canvas_wrap, orient="horizontal", command=self.m_canvas.xview)
        self.grid_box = tk.Frame(self.m_canvas, bg=BG_CARD)
        self.grid_box.bind("<Configure>", lambda _e: self.m_canvas.configure(scrollregion=self.m_canvas.bbox("all")))
        self.m_canvas.create_window((0, 0), window=self.grid_box, anchor="nw")
        self.m_canvas.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        self.m_canvas.grid(row=0, column=0, sticky="nsew")
        v_scroll.grid(row=0, column=1, sticky="ns")
        h_scroll.grid(row=1, column=0, sticky="ew")
        canvas_wrap.grid_columnconfigure(0, weight=1)

        footer_bar = tk.Frame(top, bg="#eff6ff", highlightbackground="#bfdbfe", highlightthickness=1)
        footer_bar.pack(fill="x", pady=(6, 0))
        self.var_grand = tk.StringVar(value="Total: 0 Stitches | 0.00 Exact Cones (0 Cones)")
        tk.Label(footer_bar, textvariable=self.var_grand, bg="#eff6ff", fg=NAVY_DARK, font=("Segoe UI", 10, "bold")).pack(side="left", padx=10, pady=5)
        self.render_machine_rows()

        mid = ttk.Frame(self.t_floor); mid.pack(fill="x", pady=5)
        ttk.Button(mid, text="Select All", command=lambda: self.check_all(self.tree, True)).pack(side="left", padx=2)
        ttk.Button(mid, text="Uncheck All", command=lambda: self.check_all(self.tree, False)).pack(side="left", padx=2)
        ttk.Button(mid, text="Delete Checked", style="Danger.TButton", command=self.delete_checked_logs).pack(side="left", padx=8)
        ttk.Button(mid, text="Return Cones", command=self.return_popup).pack(side="right")

        bot = ttk.LabelFrame(self.t_floor, text="Machine Orders", padding=6)
        bot.pack(fill="both", expand=True)
        tree_wrap = tk.Frame(bot, bg=BG_CARD); tree_wrap.pack(fill="both", expand=True)
        cols = ("Sel", "ID", "Date", "Party", "Machine", "Design", "Cloth", "Rem/Tot Qty", "Unit", "Rem/Tot Rep", "Rem Stitches", "Cones", "Ret", "Status")
        self.tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", height=9)
        for c, w in zip(cols, [35, 32, 85, 90, 100, 95, 70, 82, 65, 75, 85, 48, 38, 115]):
            self.tree.heading(c, text=c); self.tree.column(c, width=w, anchor="center")
        self.tree.bind("<Button-1>", lambda e: self.toggle_check(self.tree, e))
        self.attach_tree_scrollbars(tree_wrap, self.tree)

    def render_machine_rows(self):
        for w in self.grid_box.winfo_children(): w.destroy()
        self.rows_ui.clear()
        headers = ["Machine (Yds)", "Party Name", "Party Cloth Lot", "File", "Design", "Stitches", "Heads", "Qty", "Unit", "Rep", "RPM", "Emb", "Thread", "Seq", "Cone", "Shade", "Op", "Cones", "Time", "Action"]
        for c, h in enumerate(headers):
            tk.Label(self.grid_box, text=h, bg="#e2e8f0", fg=NAVY_DARK, font=("Segoe UI", 8, "bold"), padx=4, pady=4).grid(row=0, column=c, padx=1, pady=(0, 3), sticky="ew")

        cone_names = [c["name"] for c in self.cfg["cones"]]
        for r_idx, m in enumerate(self.cfg["machines"], start=1):
            row_bg = "#ffffff" if r_idx % 2 else "#f8fafc"
            yds = float(m.get("yards", 10.0))
            tk.Label(self.grid_box, text=f"{m['name']} ({yds:g}y)", bg=row_bg, fg=NAVY_DARK, font=("Segoe UI", 8, "bold")).grid(row=r_idx, column=0, padx=3, pady=3, sticky="w")
            cb_pt, cb_cl = ttk.Combobox(self.grid_box, width=10), ttk.Combobox(self.grid_box, width=13, state="readonly")
            e_des, e_st = ttk.Entry(self.grid_box, width=10), ttk.Entry(self.grid_box, width=6)
            e_hd = ttk.Entry(self.grid_box, width=4); e_hd.insert(0, str(m["heads"]))
            cb_un = ttk.Combobox(self.grid_box, values=self.cfg["cloth_units"], width=7, state="readonly"); cb_un.set(self.cfg["cloth_units"][0])
            init_qt = f"{yds:g}" if any(k in cb_un.get().lower() for k in ("yard", "yds", "gaz")) else str(m["heads"])
            e_qt = ttk.Entry(self.grid_box, width=5); e_qt.insert(0, init_qt)
            e_rp = ttk.Entry(self.grid_box, width=4); e_rp.insert(0, "1")
            e_rpm = ttk.Entry(self.grid_box, width=4); e_rpm.insert(0, "750")
            cb_em = ttk.Combobox(self.grid_box, values=self.cfg["emb_types"], width=8, state="readonly"); cb_em.set(self.cfg["emb_types"][0])
            cb_th = ttk.Combobox(self.grid_box, values=self.cfg["thread_types"], width=8, state="readonly"); cb_th.set(self.cfg["thread_types"][0])
            cb_at = ttk.Combobox(self.grid_box, values=self.cfg["attachments"], width=8, state="readonly"); cb_at.set(self.cfg["attachments"][0])
            cb_cn = ttk.Combobox(self.grid_box, values=cone_names, width=8, state="readonly"); cb_cn.set(cone_names[0])
            cb_sk, e_op = ttk.Combobox(self.grid_box, width=9, state="readonly"), ttk.Entry(self.grid_box, width=7)
            v_res, v_time = tk.StringVar(value="0 (0.0)"), tk.StringVar(value="0h 0m")

            rd = {"name": m["name"], "yards": yds, "pt": cb_pt, "cl": cb_cl, "des": e_des, "st": e_st, "hd": e_hd, "qt": e_qt, "un": cb_un, "rp": e_rp, "rpm": e_rpm, "em": cb_em, "th": cb_th, "at": cb_at, "cn": cb_cn, "sk": cb_sk, "op": e_op, "res": v_res, "time": v_time}
            cb_pt.grid(row=r_idx, column=1, padx=1); cb_cl.grid(row=r_idx, column=2, padx=1)
            ttk.Button(self.grid_box, text="File", width=4, command=lambda x=rd: self.pick_dst(x)).grid(row=r_idx, column=3, padx=1)
            for col_i, wid in enumerate([e_des, e_st, e_hd, e_qt, cb_un, e_rp, e_rpm, cb_em, cb_th, cb_at, cb_cn, cb_sk, e_op], start=4):
                wid.grid(row=r_idx, column=col_i, padx=1, pady=2); wid.bind("<Return>", lambda _e, x=rd: self.start_and_deduct(x))
            tk.Label(self.grid_box, textvariable=v_res, bg=row_bg, fg=BLUE_BTN, font=("Segoe UI", 8, "bold")).grid(row=r_idx, column=17, padx=2)
            tk.Label(self.grid_box, textvariable=v_time, bg=row_bg, fg=RED_BTN, font=("Segoe UI", 8, "bold")).grid(row=r_idx, column=18, padx=2)
            ttk.Button(self.grid_box, text="Start", style="Success.TButton", width=6, command=lambda x=rd: self.start_and_deduct(x)).grid(row=r_idx, column=19, padx=2)

            cb_pt.bind("<<ComboboxSelected>>", lambda _e, x=rd: self.on_party_selected(x))
            cb_pt.bind("<KeyRelease>", lambda _e, x=rd: self.on_party_selected(x))
            cb_cl.bind("<<ComboboxSelected>>", lambda _e, x=rd: self.on_cloth_lot_selected(x))
            cb_un.bind("<<ComboboxSelected>>", lambda _e, x=rd: self.calc_row(x, True))
            for w in (e_st, e_hd, e_qt): w.bind("<KeyRelease>", lambda _e, x=rd: self.calc_row(x, True))
            for w in (e_rp, e_rpm): w.bind("<KeyRelease>", lambda _e, x=rd: self.calc_row(x, False))
            cb_cn.bind("<<ComboboxSelected>>", lambda _e, x=rd: self.calc_row(x, True))
            self.rows_ui.append(rd)

    def on_party_selected(self, rd):
        party = rd["pt"].get().strip()
        lots = self.party_cloth_map.get(party, [])
        opts = ["Manual"] + [f"{x[1]} ({x[3]} {x[2]})" for x in lots]
        rd["cl"]["values"] = opts
        rd["cl"].set(opts[1] if len(opts) > 1 else opts[0])
        self.on_cloth_lot_selected(rd)

    def on_cloth_lot_selected(self, rd):
        party, sel = rd["pt"].get().strip(), rd["cl"].get()
        for item in self.party_cloth_map.get(party, []):
            if f"{item[1]} ({item[3]} {item[2]})" == sel:
                rd["un"].set(item[2])
                self.calc_row(rd, True)
                break

    def pick_dst(self, rd):
        path = filedialog.askopenfilename(filetypes=[("DST & ZIP Files", "*.dst *.zip"), ("All", "*.*")])
        if not path: return
        try:
            st, _, clean_name = db.read_dst_info(path)
            rd["des"].delete(0, tk.END); rd["des"].insert(0, clean_name)
            if st > 0: rd["st"].delete(0, tk.END); rd["st"].insert(0, str(st))
            else: messagebox.showwarning("Notice", "No stitches found.")
            self.calc_row(rd, True)
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def calc_row(self, rd, auto_rep=True):
        try:
            st, hd = int(rd["st"].get() or 0), max(1, int(rd["hd"].get() or 1))
            qt, rpm = max(0.1, float(rd["qt"].get() or 1)), max(100, int(rd["rpm"].get() or 750))
            is_yards = any(k in rd["un"].get().strip().lower() for k in ("yard", "yds", "gaz"))
            divisor = max(0.1, float(rd["yards"])) if is_yards else float(hd)
            if auto_rep:
                rp = round(qt / divisor, 2)
                rd["rp"].delete(0, tk.END); rd["rp"].insert(0, f"{rp:g}")
            else:
                rp = max(0.01, float(rd["rp"].get() or 1))
            tot_st = round(st * hd * rp)
            ratio = next((int(c["ratio"]) for c in self.cfg["cones"] if c["name"] == rd["cn"].get()), 750000)
            exact = tot_st / max(1, ratio)
            iss = math.ceil(exact) if tot_st > 0 else 0
            rd["res"].set(f"{iss} ({exact:.2f})")
            hrs, mins = divmod(round(((st * rp) / rpm) * 1.20) if st > 0 else 0, 60)
            rd["time"].set(f"{hrs}h {mins}m")
            rd["calc"] = (st, hd, qt, rp, tot_st, round(exact, 2), iss, f"{hrs}h {mins}m")
        except ValueError:
            rd["res"].set("Err"); rd["time"].set("-"); rd["calc"] = None
        g_st = sum(r["calc"][4] for r in self.rows_ui if r.get("calc"))
        g_cn = sum(r["calc"][5] for r in self.rows_ui if r.get("calc"))
        self.var_grand.set(f"Total: {g_st:,} Stitches | {g_cn:.2f} Exact Cones ({math.ceil(g_cn)} Cones)")

    def start_and_deduct(self, rd):
        self.calc_row(rd, False)
        c, des = rd.get("calc"), rd["des"].get().strip()
        if not des or not c or c[4] <= 0:
            messagebox.showwarning("Missing Info", f"Enter Design & Stitches for {rd['name']}."); return
        st_pc, hd, qt, rp, tot_st, exact, iss, est_str = c
        party, unit, now = rd["pt"].get().strip() or "Walk-In", rd["un"].get(), datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

        th_info = self.thread_map.get(rd["sk"].get())
        sk_id, th_lbl = None, rd["cn"].get()
        if th_info:
            sk_id, th_lbl, avail = th_info
            if iss > avail and not messagebox.askyesno("Low Thread", f"Only {avail} cones left. Deduct anyway?"): return
            with sqlite3.connect(db.DB_FILE) as conn:
                conn.execute("UPDATE thread_stock SET qty_in_stock=?, updated_at=? WHERE id=?", (max(0, avail - iss), now, sk_id))

        rw_id, cl_name = None, rd["cl"].get().split(" (")[0]
        if cl_name == "Manual": cl_name = self.cfg["cloth_types"][0]
        for item in self.party_cloth_map.get(party, []):
            if f"{item[1]} ({item[3]} {item[2]})" == rd["cl"].get():
                rw_id, cl_name, unit, raw_avail = item
                if qt > raw_avail and not messagebox.askyesno("Low Cloth", f"Only {raw_avail} {unit} left. Deduct anyway?"): return
                with sqlite3.connect(db.DB_FILE) as conn:
                    conn.execute("UPDATE raw_cloth_stock SET qty_avail=?, updated_at=? WHERE id=?", (max(0, round(raw_avail - qt, 2)), now, rw_id))
                break

        with sqlite3.connect(db.DB_FILE) as conn:
            conn.execute(
                """INSERT INTO floor_logs (created_at, party_name, machine, mach_yards, operator_name, design_name,
                   cloth_type, unit_type, emb_type, thread_type, attachment, stitches_per_pc, heads, qty_total, qty_rem,
                   repeats_total, repeats_rem, total_stitches, stock_id, raw_cloth_id, thread_label, exact_cones, cones_issued, cones_returned, status)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,?)""",
                (now, party, f"{rd['name']} ({rd['yards']:g}y)", rd["yards"], rd["op"].get().strip() or "Unassigned", des,
                 cl_name, unit, rd["em"].get(), rd["th"].get(), rd["at"].get(), st_pc, hd, qt, qt, rp, rp, tot_st, sk_id, rw_id, th_lbl, exact, iss, f"Active (~{est_str})"),
            )
        self.reload_all()
        messagebox.showinfo("Started", f"{rd['name']}: {des} ({qt:g} {unit} / {rp:g} reps)")

    def delete_checked_logs(self):
        ids = self.get_checked_ids(self.tree)
        if not ids: return
        if messagebox.askyesno("Delete", f"Delete {len(ids)} job(s)?"):
            with sqlite3.connect(db.DB_FILE) as conn: conn.executemany("DELETE FROM floor_logs WHERE id=?", [(i,) for i in ids])
            self.reload_all()

    def return_popup(self):
        sel = self.tree.selection()
        if not sel: return
        vals = self.tree.item(sel[0])["values"]
        rid, iss = vals[1], int(vals[11])
        pop = tk.Toplevel(self.root); pop.title(f"Return Cones #{rid}"); pop.geometry("280x150"); pop.configure(bg=BG_CARD)
        ttk.Label(pop, text=f"Issued: {iss} | Returned:").pack(pady=4)
        e_ret = ttk.Entry(pop); e_ret.insert(0, str(iss)); e_ret.pack()
        ttk.Label(pop, text="Usable to Restock:").pack(pady=4)
        e_rst = ttk.Entry(pop); e_rst.insert(0, "0"); e_rst.pack()
        def save_r():
            ret, rst = int(e_ret.get()), int(e_rst.get() or 0)
            with sqlite3.connect(db.DB_FILE) as conn:
                sid = conn.execute("SELECT stock_id FROM floor_logs WHERE id=?", (rid,)).fetchone()
                conn.execute("UPDATE floor_logs SET cones_returned=? WHERE id=?", (ret, rid))
                if rst > 0 and sid and sid[0]: conn.execute("UPDATE thread_stock SET qty_in_stock=qty_in_stock+? WHERE id=?", (rst, sid[0]))
            pop.destroy(); self.reload_all()
        ttk.Button(pop, text="Save", style="Success.TButton", command=save_r).pack(pady=8)

    def reload_logs(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        with sqlite3.connect(db.DB_FILE) as conn:
            rows = conn.execute("SELECT id,created_at,party_name,machine,design_name,cloth_type,qty_rem,qty_total,unit_type,repeats_rem,repeats_total,total_stitches,cones_issued,cones_returned,status FROM floor_logs ORDER BY id DESC").fetchall()
        self.active_job_map, job_opts = {}, []
        for r in rows:
            self.tree.insert("", tk.END, values=("☐", r[0], r[1][:10], r[2], r[3], r[4], r[5], f"{r[6]:g}/{r[7]:g}", r[8], f"{r[9]:g}/{r[10]:g}", f"{r[11]:,}", r[12], r[13], r[14]))
            if r[6] > 0 or r[9] > 0:
                lbl = f"Job #{r[0]} | {r[2]} - {r[3]} ({r[4]}) | Rem: {r[6]:g} {r[8]} / {r[9]:g} reps"
                self.active_job_map[lbl] = r[0]; job_opts.append(lbl)
        self.style_tree_rows(self.tree)
        if hasattr(self, "cb_daily_job"):
            self.cb_daily_job["values"] = job_opts; self.cb_daily_job.set(job_opts[0] if job_opts else "")
    def build_daily_tab(self):
        box = ttk.LabelFrame(self.t_daily, text="Log Daily Work", padding=12)
        box.pack(fill="x", pady=(0, 8))
        ttk.Label(box, text="Active Machine Job:").grid(row=0, column=0, sticky="w", pady=4)
        self.cb_daily_job = ttk.Combobox(box, width=58, state="readonly"); self.cb_daily_job.grid(row=0, column=1, columnspan=3, sticky="w", padx=6, pady=4)
        ttk.Label(box, text="Work Date:").grid(row=0, column=4, sticky="w", pady=4)
        self.dw_date = ttk.Entry(box, width=14); self.dw_date.insert(0, datetime.datetime.now().strftime("%Y-%m-%d")); self.dw_date.grid(row=0, column=5, padx=6)
        ttk.Label(box, text="Operator Name:").grid(row=1, column=0, sticky="w", pady=4)
        self.dw_op = ttk.Entry(box, width=20); self.dw_op.grid(row=1, column=1, sticky="w", padx=6)
        ttk.Label(box, text="Repeats Done:").grid(row=1, column=2, sticky="w", pady=4)
        self.dw_reps = ttk.Entry(box, width=10); self.dw_reps.insert(0, "1"); self.dw_reps.grid(row=1, column=3, sticky="w", padx=6)
        ttk.Label(box, text="Qty Done:").grid(row=1, column=4, sticky="w", pady=4)
        self.dw_qty = ttk.Entry(box, width=14); self.dw_qty.grid(row=1, column=5, sticky="w", padx=6)
        ttk.Label(box, text="Faults / Note:").grid(row=2, column=0, sticky="w", pady=4)
        self.dw_fault = ttk.Entry(box, width=58); self.dw_fault.insert(0, "No faults"); self.dw_fault.grid(row=2, column=1, columnspan=3, sticky="w", padx=6)
        ttk.Button(box, text="Log Work", style="Success.TButton", command=self.save_daily_work).grid(row=2, column=4, columnspan=2, padx=6)

        bar = ttk.Frame(self.t_daily); bar.pack(fill="x", pady=(0, 4))
        ttk.Button(bar, text="Select All", command=lambda: self.check_all(self.dw_tree, True)).pack(side="left", padx=2)
        ttk.Button(bar, text="Uncheck All", command=lambda: self.check_all(self.dw_tree, False)).pack(side="left", padx=2)
        ttk.Button(bar, text="Delete Checked", style="Danger.TButton", command=self.delete_checked_daily).pack(side="left", padx=6)

        tree_wrap = tk.Frame(self.t_daily, bg=BG_CARD); tree_wrap.pack(fill="both", expand=True)
        cols = ("Sel", "ID", "Date", "Job #", "Party", "Machine", "Operator", "Design", "Reps Done", "Qty Done", "Unit", "Stitches Done", "Faults")
        self.dw_tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", height=13)
        for c, w in zip(cols, [35, 35, 85, 50, 95, 95, 95, 110, 70, 70, 65, 95, 160]):
            self.dw_tree.heading(c, text=c); self.dw_tree.column(c, width=w, anchor="center")
        self.dw_tree.bind("<Button-1>", lambda e: self.toggle_check(self.dw_tree, e))
        self.attach_tree_scrollbars(tree_wrap, self.dw_tree)

    def save_daily_work(self):
        job_id = self.active_job_map.get(self.cb_daily_job.get())
        if not job_id: messagebox.showwarning("No Active Job", "Select an active machine job first."); return
        try:
            reps_done, qty_done = max(0.0, float(self.dw_reps.get() or 0)), max(0.0, float(self.dw_qty.get() or 0))
            if reps_done <= 0 and qty_done <= 0: raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Enter Repeats Done or Qty Done > 0."); return
        with sqlite3.connect(db.DB_FILE) as conn:
            job = conn.execute("SELECT party_name, machine, mach_yards, operator_name, design_name, cloth_type, unit_type, stitches_per_pc, heads, qty_rem, repeats_rem FROM floor_logs WHERE id=?", (job_id,)).fetchone()
            if not job: return
            party, mach, mach_yards, def_op, des, cl, unit, st_pc, heads, qty_rem, reps_rem = job
            is_yards = any(k in (unit or "").strip().lower() for k in ("yard", "yds", "gaz"))
            mult = float(mach_yards or 10.0) if is_yards else float(heads)
            if qty_done == 0:
                qty_done = min(qty_rem, round(reps_done * mult, 2))
            elif reps_done == 0:
                reps_done = round(qty_done / max(0.1, mult), 2)
            stitches_done = round(st_pc * heads * reps_done)
            new_q_rem = max(0.0, round(qty_rem - qty_done, 2))
            new_r_rem = max(0.0, round(reps_rem - reps_done, 2))
            status = "Completed" if (new_q_rem == 0 and new_r_rem == 0) else f"Active ({new_q_rem:g} {unit} left)"
            op_name, w_date, now = self.dw_op.get().strip() or def_op, self.dw_date.get().strip() or datetime.datetime.now().strftime("%Y-%m-%d"), datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            conn.execute("INSERT INTO daily_work_logs (work_date, floor_job_id, party_name, machine, operator_name, design_name, repeats_done, qty_done, unit_type, stitches_done, fault_note) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                         (w_date, job_id, party, mach, op_name, des, reps_done, qty_done, unit, stitches_done, self.dw_fault.get().strip() or "None"))
            conn.execute("UPDATE floor_logs SET qty_rem=?, repeats_rem=?, total_stitches=?, status=? WHERE id=?", (new_q_rem, new_r_rem, round(st_pc * heads * new_r_rem), status, job_id))
            if qty_done > 0:
                ex = conn.execute("SELECT id FROM ready_stock WHERE party_name=? AND design_name=? AND cloth_type=? AND unit_type=?", (party, des, cl, unit)).fetchone()
                if ex: conn.execute("UPDATE ready_stock SET qty_ready=qty_ready+?, updated_at=? WHERE id=?", (qty_done, now, ex[0]))
                else: conn.execute("INSERT INTO ready_stock (party_name, design_name, cloth_type, unit_type, qty_ready, updated_at) VALUES (?,?,?,?,?,?)", (party, des, cl, unit, qty_done, now))
        self.dw_qty.delete(0, tk.END); self.reload_all()
        messagebox.showinfo("Logged", f"Logged {qty_done:g} {unit} ({stitches_done:,} stitches) for {op_name}.")

    def delete_checked_daily(self):
        ids = self.get_checked_ids(self.dw_tree)
        if not ids: messagebox.showinfo("Select Rows", "Tick checkboxes first."); return
        if messagebox.askyesno("Confirm Delete", f"Delete {len(ids)} checked record(s)?"):
            with sqlite3.connect(db.DB_FILE) as conn: conn.executemany("DELETE FROM daily_work_logs WHERE id=?", [(i,) for i in ids])
            self.reload_all()

    def reload_daily_work(self):
        for r in self.dw_tree.get_children(): self.dw_tree.delete(r)
        with sqlite3.connect(db.DB_FILE) as conn:
            rows = conn.execute("SELECT id,work_date,floor_job_id,party_name,machine,operator_name,design_name,repeats_done,qty_done,unit_type,stitches_done,fault_note FROM daily_work_logs ORDER BY work_date DESC, id DESC").fetchall()
        for r in rows: self.dw_tree.insert("", tk.END, values=("☐", r[0], r[1], r[2], r[3], r[4], r[5], r[6], f"{r[7]:g}", f"{r[8]:g}", r[9], f"{r[10]:,}", r[11]))
        self.style_tree_rows(self.dw_tree)

    def build_op_tab(self):
        top_card = ttk.LabelFrame(self.t_op, text="Filter Operator Performance", padding=10); top_card.pack(fill="x", pady=(0, 8))
        ttk.Label(top_card, text="Operator Name:").pack(side="left")
        self.cb_op_filter = ttk.Combobox(top_card, width=20); self.cb_op_filter.pack(side="left", padx=6)
        self.cb_op_filter.bind("<<ComboboxSelected>>", lambda _e: self.reload_op_stats()); self.cb_op_filter.bind("<KeyRelease>", lambda _e: self.reload_op_stats())
        ttk.Label(top_card, text="Month (YYYY-MM):").pack(side="left", padx=(10, 2))
        self.op_month = ttk.Entry(top_card, width=11); self.op_month.insert(0, datetime.datetime.now().strftime("%Y-%m")); self.op_month.pack(side="left", padx=4)
        self.op_month.bind("<KeyRelease>", lambda _e: self.reload_op_stats())
        ttk.Button(top_card, text="Show Monthly Sum", command=self.reload_op_stats).pack(side="left", padx=4)
        ttk.Button(top_card, text="All Time", command=lambda: (self.op_month.delete(0, tk.END), self.cb_op_filter.set("All Operators"), self.reload_op_stats())).pack(side="left", padx=4)

        bar = ttk.Frame(self.t_op); bar.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="Select All", command=lambda: self.check_all(self.op_tree, True)).pack(side="left", padx=2)
        ttk.Button(bar, text="Uncheck All", command=lambda: self.check_all(self.op_tree, False)).pack(side="left", padx=2)
        ttk.Button(bar, text="Delete Checked", style="Danger.TButton", command=self.delete_checked_op).pack(side="left", padx=6)
        sum_pill = tk.Frame(bar, bg="#dcfce7", highlightbackground="#86efac", highlightthickness=1); sum_pill.pack(side="right")
        self.var_op_sum = tk.StringVar(value="Monthly Sum: 0 Stitches | 0 Repeats | 0 Qty")
        tk.Label(sum_pill, textvariable=self.var_op_sum, bg="#dcfce7", fg="#14532d", font=("Segoe UI", 10, "bold")).pack(padx=10, pady=3)

        tree_wrap = tk.Frame(self.t_op, bg=BG_CARD); tree_wrap.pack(fill="both", expand=True)
        cols = ("Sel", "Day / Date", "Operator", "Machines", "Designs", "Repeats Done", "Qty Done", "Unit", "Day Stitches")
        self.op_tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", height=15)
        for c, w in zip(cols, [35, 100, 120, 130, 150, 85, 80, 75, 130]):
            self.op_tree.heading(c, text=c); self.op_tree.column(c, width=w, anchor="center")
        self.op_tree.bind("<Button-1>", lambda e: self.toggle_check(self.op_tree, e))
        self.attach_tree_scrollbars(tree_wrap, self.op_tree)

    def delete_checked_op(self):
        keys = [(self.op_tree.item(i, "values")[1], self.op_tree.item(i, "values")[2]) for i in self.op_tree.get_children() if self.op_tree.item(i, "values")[0] == "☑"]
        if not keys: messagebox.showinfo("Select Rows", "Tick checkboxes first."); return
        if messagebox.askyesno("Confirm Delete", f"Delete {len(keys)} checked operator day(s)?"):
            with sqlite3.connect(db.DB_FILE) as conn: conn.executemany("DELETE FROM daily_work_logs WHERE work_date=? AND operator_name=?", keys)
            self.reload_all()

    def reload_op_stats(self):
        with sqlite3.connect(db.DB_FILE) as conn:
            ops = ["All Operators"] + [r[0] for r in conn.execute("SELECT DISTINCT operator_name FROM daily_work_logs ORDER BY operator_name").fetchall()]
            self.cb_op_filter["values"] = ops
            if not self.cb_op_filter.get(): self.cb_op_filter.set("All Operators")
            sel_op, mo = self.cb_op_filter.get().strip(), self.op_month.get().strip()
            sql = "SELECT work_date, operator_name, GROUP_CONCAT(DISTINCT machine), GROUP_CONCAT(DISTINCT design_name), SUM(repeats_done), SUM(qty_done), GROUP_CONCAT(DISTINCT unit_type), SUM(stitches_done) FROM daily_work_logs WHERE 1=1"
            params = []
            if sel_op and sel_op != "All Operators": sql += " AND LOWER(operator_name) LIKE ?"; params.append(f"%{sel_op.lower()}%")
            if mo: sql += " AND substr(work_date,1,7)=?"; params.append(mo)
            rows = conn.execute(sql + " GROUP BY work_date, operator_name ORDER BY work_date ASC, operator_name ASC", params).fetchall()
        for r in self.op_tree.get_children(): self.op_tree.delete(r)
        tot_st, tot_rp, tot_qt = 0, 0.0, 0.0
        for r in rows:
            rp_v, qt_v, st_v = r[4] or 0.0, r[5] or 0.0, r[7] or 0
            tot_rp += rp_v; tot_qt += qt_v; tot_st += st_v
            self.op_tree.insert("", tk.END, values=("☐", r[0], r[1], r[2], r[3], f"{rp_v:g}", f"{qt_v:g}", r[6], f"{st_v:,}"))
        self.style_tree_rows(self.op_tree)
        self.var_op_sum.set(f"{sel_op or 'All Operators'} ({mo or 'All Months'}) Monthly Sum: {tot_st:,} Stitches  |  {tot_rp:g} Reps  |  {tot_qt:g} Qty")

    def build_thread_tab(self):
        top = ttk.LabelFrame(self.t_thread, text="Add Thread Stock", padding=10); top.pack(fill="x", pady=(0, 6))
        self.s_code, self.s_col, self.s_brd, self.s_qty = ttk.Entry(top, width=12), ttk.Entry(top, width=14), ttk.Entry(top, width=12), ttk.Entry(top, width=8)
        self.s_cn = ttk.Combobox(top, values=[c["name"] for c in self.cfg["cones"]], width=16, state="readonly"); self.s_cn.set(self.cfg["cones"][0]["name"])
        for i, (lbl, w) in enumerate([("Shade:", self.s_code), ("Color:", self.s_col), ("Brand:", self.s_brd), ("Cone:", self.s_cn), ("Qty:", self.s_qty)]):
            ttk.Label(top, text=lbl).grid(row=0, column=i*2, padx=4); w.grid(row=0, column=i*2+1, padx=4)
        ttk.Button(top, text="+ Add Thread", style="Success.TButton", command=self.add_thread).grid(row=0, column=10, padx=8)
        bar = ttk.Frame(self.t_thread); bar.pack(fill="x", pady=(0, 4))
        ttk.Button(bar, text="Select All", command=lambda: self.check_all(self.th_tree, True)).pack(side="left", padx=2)
        ttk.Button(bar, text="Uncheck All", command=lambda: self.check_all(self.th_tree, False)).pack(side="left", padx=2)
        ttk.Button(bar, text="Delete Checked", style="Danger.TButton", command=lambda: self.del_checked(self.th_tree, "thread_stock")).pack(side="left", padx=6)

        tree_wrap = tk.Frame(self.t_thread, bg=BG_CARD); tree_wrap.pack(fill="both", expand=True)
        self.th_tree = ttk.Treeview(tree_wrap, columns=("Sel", "ID", "Shade", "Color", "Brand", "Cone", "Available", "Updated"), show="headings")
        for c, w in zip(("Sel", "ID", "Shade", "Color", "Brand", "Cone", "Available", "Updated"), [35, 40, 100, 120, 110, 150, 100, 120]):
            self.th_tree.heading(c, text=c); self.th_tree.column(c, width=w, anchor="center")
        self.th_tree.bind("<Button-1>", lambda e: self.toggle_check(self.th_tree, e))
        self.attach_tree_scrollbars(tree_wrap, self.th_tree)

    def add_thread(self):
        if self.s_code.get().strip() and self.s_qty.get().isdigit():
            with sqlite3.connect(db.DB_FILE) as conn:
                conn.execute("INSERT INTO thread_stock (shade_code,color_name,brand,cone_type,qty_in_stock,min_alert,updated_at) VALUES (?,?,?,?,?,10,?)",
                             (self.s_code.get().strip(), self.s_col.get().strip(), self.s_brd.get().strip(), self.s_cn.get(), int(self.s_qty.get()), datetime.datetime.now().strftime("%Y-%m-%d %H:%M")))
            for e in (self.s_code, self.s_col, self.s_brd, self.s_qty): e.delete(0, tk.END)
            self.reload_all_stock(); self.refresh_kpis()

    def build_cloth_tab(self):
        split = ttk.Frame(self.t_cloth); split.pack(fill="both", expand=True)
        left = ttk.LabelFrame(split, text="Party Raw Cloth Stock", padding=8); left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        f1 = ttk.Frame(left); f1.pack(fill="x", pady=(0, 6))
        ttk.Label(f1, text="Party:").grid(row=0, column=0); self.rc_party = ttk.Entry(f1, width=12); self.rc_party.grid(row=0, column=1, padx=2)
        ttk.Label(f1, text="Cloth:").grid(row=0, column=2); self.rc_type = ttk.Combobox(f1, values=self.cfg["cloth_types"], width=9, state="readonly"); self.rc_type.set(self.cfg["cloth_types"][0]); self.rc_type.grid(row=0, column=3, padx=2)
        ttk.Label(f1, text="Qty:").grid(row=1, column=0, pady=4); self.rc_qty = ttk.Entry(f1, width=12); self.rc_qty.grid(row=1, column=1, padx=2)
        ttk.Label(f1, text="Unit:").grid(row=1, column=2); self.rc_unit = ttk.Combobox(f1, values=self.cfg["cloth_units"], width=9, state="readonly"); self.rc_unit.set(self.cfg["cloth_units"][0]); self.rc_unit.grid(row=1, column=3, padx=2)
        ttk.Button(f1, text="+ Add Cloth", style="Success.TButton", command=self.add_raw_cloth).grid(row=0, column=4, rowspan=2, padx=6)
        b1 = ttk.Frame(left); b1.pack(fill="x", pady=(0, 4))
        ttk.Button(b1, text="Select All", command=lambda: self.check_all(self.rc_tree, True)).pack(side="left", padx=2)
        ttk.Button(b1, text="Delete Checked", style="Danger.TButton", command=lambda: self.del_checked(self.rc_tree, "raw_cloth_stock")).pack(side="right")

        rc_wrap = tk.Frame(left, bg=BG_CARD); rc_wrap.pack(fill="both", expand=True)
        self.rc_tree = ttk.Treeview(rc_wrap, columns=("Sel", "ID", "Party Name", "Cloth", "Qty Avail", "Unit", "Updated"), show="headings")
        for c, w in zip(("Sel", "ID", "Party Name", "Cloth", "Qty Avail", "Unit", "Updated"), [32, 32, 105, 85, 75, 75, 100]):
            self.rc_tree.heading(c, text=c); self.rc_tree.column(c, width=w, anchor="center")
        self.rc_tree.bind("<Button-1>", lambda e: self.toggle_check(self.rc_tree, e))
        self.attach_tree_scrollbars(rc_wrap, self.rc_tree)

        right = ttk.LabelFrame(split, text="Ready Stock", padding=8); right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        rbar = ttk.Frame(right); rbar.pack(fill="x", pady=(0, 6))
        ttk.Button(rbar, text="Deliver Selected", style="Success.TButton", command=self.dispatch_ready).pack(side="left")
        ttk.Button(rbar, text="Select All", command=lambda: self.check_all(self.rd_tree, True)).pack(side="left", padx=4)
        ttk.Button(rbar, text="Delete Checked", style="Danger.TButton", command=lambda: self.del_checked(self.rd_tree, "ready_stock")).pack(side="right")

        rd_wrap = tk.Frame(right, bg=BG_CARD); rd_wrap.pack(fill="both", expand=True)
        self.rd_tree = ttk.Treeview(rd_wrap, columns=("Sel", "ID", "Party", "Design", "Cloth", "Ready Qty", "Unit", "Updated"), show="headings")
        for c, w in zip(("Sel", "ID", "Party", "Design", "Cloth", "Ready Qty", "Unit", "Updated"), [32, 32, 85, 95, 75, 70, 65, 95]):
            self.rd_tree.heading(c, text=c); self.rd_tree.column(c, width=w, anchor="center")
        self.rd_tree.bind("<Button-1>", lambda e: self.toggle_check(self.rd_tree, e))
        self.attach_tree_scrollbars(rd_wrap, self.rd_tree)

    def add_raw_cloth(self):
        try:
            party, qty = self.rc_party.get().strip(), float(self.rc_qty.get())
            if not party or qty <= 0: raise ValueError
        except ValueError: messagebox.showwarning("Missing Info", "Enter Party Name and Qty > 0."); return
        with sqlite3.connect(db.DB_FILE) as conn:
            conn.execute("INSERT INTO raw_cloth_stock (party_name,cloth_type,unit_type,qty_avail,updated_at) VALUES (?,?,?,?,?)", (party, self.rc_type.get(), self.rc_unit.get(), qty, datetime.datetime.now().strftime("%Y-%m-%d %H:%M")))
        self.rc_qty.delete(0, tk.END); self.reload_all_stock(); self.refresh_kpis()

    def dispatch_ready(self):
        sel = self.rd_tree.selection()
        if not sel: return
        vals = self.rd_tree.item(sel[0])["values"]
        rid, avail, unit = vals[1], float(vals[5]), vals[6]
        pop = tk.Toplevel(self.root); pop.title("Deliver Ready Stock"); pop.geometry("280x130"); pop.configure(bg=BG_CARD)
        ttk.Label(pop, text=f"Ready: {avail:g} {unit} | Qty Delivered:").pack(pady=6)
        e_d = ttk.Entry(pop); e_d.insert(0, f"{avail:g}"); e_d.pack()
        def go():
            rem = max(0.0, round(avail - float(e_d.get() or 0), 2))
            with sqlite3.connect(db.DB_FILE) as conn: conn.execute("UPDATE ready_stock SET qty_ready=?, updated_at=? WHERE id=?", (rem, datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), rid))
            pop.destroy(); self.reload_all_stock(); self.refresh_kpis()
        ttk.Button(pop, text="Confirm Delivery", style="Success.TButton", command=go).pack(pady=8)

    def del_checked(self, tree_w, table_name):
        ids = self.get_checked_ids(tree_w)
        if not ids: messagebox.showinfo("Select Rows", "Tick checkboxes first."); return
        if messagebox.askyesno("Confirm Delete", f"Delete {len(ids)} checked item(s)?"):
            with sqlite3.connect(db.DB_FILE) as conn: conn.executemany(f"DELETE FROM {table_name} WHERE id=?", [(i,) for i in ids])
            self.reload_all_stock(); self.refresh_kpis()

    def reload_all_stock(self):
        for t in (self.th_tree, self.rc_tree, self.rd_tree):
            for r in t.get_children(): t.delete(r)
        with sqlite3.connect(db.DB_FILE) as conn:
            th_rows = conn.execute("SELECT id,shade_code,color_name,brand,cone_type,qty_in_stock,updated_at FROM thread_stock ORDER BY shade_code").fetchall()
            rc_rows = conn.execute("SELECT id,party_name,cloth_type,qty_avail,unit_type,updated_at FROM raw_cloth_stock ORDER BY party_name, id DESC").fetchall()
            rd_rows = conn.execute("SELECT id,party_name,design_name,cloth_type,qty_ready,unit_type,updated_at FROM ready_stock ORDER BY id DESC").fetchall()
        self.thread_map = {"No Deduct": None}; th_opts = ["No Deduct"]
        for r in th_rows:
            lbl = f"{r[1]} {r[2]} ({r[5]})"; self.thread_map[lbl] = (r[0], f"{r[1]} {r[2]}", r[5]); th_opts.append(lbl); self.th_tree.insert("", tk.END, values=("☐",) + r)
        self.party_cloth_map = {}
        for r in rc_rows: self.party_cloth_map.setdefault(r[1], []).append((r[0], r[2], r[4], r[3])); self.rc_tree.insert("", tk.END, values=("☐",) + r)
        for r in rd_rows: self.rd_tree.insert("", tk.END, values=("☐",) + r)
        for t in (self.th_tree, self.rc_tree, self.rd_tree): self.style_tree_rows(t)
        parties = sorted(self.party_cloth_map.keys())
        for rd in self.rows_ui:
            rd["pt"]["values"] = parties; rd["sk"]["values"] = th_opts
            if rd["sk"].get() not in self.thread_map: rd["sk"].set(th_opts[0])

    def build_cfg_tab(self):
        split = ttk.Frame(self.t_cfg); split.pack(fill="both", expand=True)
        left = ttk.LabelFrame(split, text="Manage Machines", padding=12); left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        list_wrap = tk.Frame(left, bg=BG_CARD); list_wrap.pack(fill="both", expand=True, pady=(0, 8))
        self.m_list = tk.Listbox(list_wrap, height=12, font=("Segoe UI", 10), bg="#f8fafc", fg=TEXT_MAIN, selectbackground=NAVY_DARK, selectforeground="#ffffff", relief="solid", borderwidth=1)
        m_vsb = ttk.Scrollbar(list_wrap, orient="vertical", command=self.m_list.yview)
        m_hsb = ttk.Scrollbar(list_wrap, orient="horizontal", command=self.m_list.xview)
        self.m_list.configure(yscrollcommand=m_vsb.set, xscrollcommand=m_hsb.set)
        self.m_list.grid(row=0, column=0, sticky="nsew")
        m_vsb.grid(row=0, column=1, sticky="ns")
        m_hsb.grid(row=1, column=0, sticky="ew")
        list_wrap.grid_rowconfigure(0, weight=1); list_wrap.grid_columnconfigure(0, weight=1)

        for m in self.cfg["machines"]: self.m_list.insert(tk.END, f"  {m['name']}  —  {m['heads']} Heads  —  {m.get('yards', 10.0)} Yards")
        f_m = ttk.Frame(left); f_m.pack(fill="x")
        ttk.Label(f_m, text="Name:").pack(side="left"); e_mn = ttk.Entry(f_m, width=12); e_mn.pack(side="left", padx=3)
        ttk.Label(f_m, text="Heads:").pack(side="left"); e_mh = ttk.Entry(f_m, width=5); e_mh.pack(side="left", padx=3)
        ttk.Label(f_m, text="Yards:").pack(side="left"); e_my = ttk.Entry(f_m, width=5); e_my.insert(0, "10"); e_my.pack(side="left", padx=3)

        def refresh_m_list():
            self.m_list.delete(0, tk.END)
            for m in self.cfg["machines"]: self.m_list.insert(tk.END, f"  {m['name']}  —  {m['heads']} Heads  —  {m.get('yards', 10.0)} Yards")
            db.save_config(self.cfg); self.render_machine_rows(); self.reload_all_stock()

        def add_m():
            try:
                nm, hd, yd = e_mn.get().strip(), int(e_mh.get()), float(e_my.get())
                if not nm or hd <= 0 or yd <= 0: raise ValueError
                self.cfg["machines"].append({"name": nm, "heads": hd, "yards": yd}); e_mn.delete(0, tk.END); e_mh.delete(0, tk.END); refresh_m_list()
            except ValueError: messagebox.showerror("Error", "Enter valid Name, Heads, and Yards.")

        def edit_m(_event=None):
            sel = self.m_list.curselection()
            if not sel: messagebox.showinfo("Select Machine", "Click a machine first."); return
            idx = sel[0]; cur = self.cfg["machines"][idx]
            pop = tk.Toplevel(self.root); pop.title(f"Edit {cur['name']}"); pop.geometry("300x190"); pop.configure(bg=BG_CARD)
            ttk.Label(pop, text="Machine Name:").pack(pady=(10, 2)); en = ttk.Entry(pop, width=20); en.insert(0, cur["name"]); en.pack()
            ttk.Label(pop, text="Heads:").pack(pady=(6, 2)); eh = ttk.Entry(pop, width=10); eh.insert(0, str(cur["heads"])); eh.pack()
            ttk.Label(pop, text="Size (Yards):").pack(pady=(6, 2)); ey = ttk.Entry(pop, width=10); ey.insert(0, str(cur.get("yards", 10.0))); ey.pack()
            def save_edit():
                try:
                    nm, hd, yd = en.get().strip(), int(eh.get()), float(ey.get())
                    if not nm or hd <= 0 or yd <= 0: raise ValueError
                    self.cfg["machines"][idx] = {"name": nm, "heads": hd, "yards": yd}; pop.destroy(); refresh_m_list()
                except ValueError: messagebox.showerror("Error", "Enter valid Name, Heads, and Yards.")
            ttk.Button(pop, text="Save Changes", style="Success.TButton", command=save_edit).pack(pady=10)

        def del_m():
            sel = self.m_list.curselection()
            if sel: self.cfg["machines"].pop(sel[0]); refresh_m_list()

        self.m_list.bind("<Double-1>", edit_m)
        ttk.Button(f_m, text="+ Add", style="Success.TButton", command=add_m).pack(side="left", padx=4)
        b_row = ttk.Frame(left); b_row.pack(fill="x", pady=(8, 0))
        ttk.Button(b_row, text="Edit Selected", command=edit_m).pack(side="left", padx=(0, 6))
        ttk.Button(b_row, text="Delete Selected", style="Danger.TButton", command=del_m).pack(side="left")

        right = ttk.LabelFrame(split, text="Add Dropdown Options", padding=12); right.pack(side="left", fill="both", expand=True, padx=(8, 0))
        cb_cat = ttk.Combobox(right, values=["cloth_types", "cloth_units", "emb_types", "thread_types", "attachments"], state="readonly", width=22); cb_cat.set("cloth_types"); cb_cat.pack(anchor="w", pady=4)
        e_val = ttk.Entry(right, width=25); e_val.pack(anchor="w", pady=4)
        def add_opt():
            if e_val.get().strip():
                self.cfg[cb_cat.get()].append(e_val.get().strip()); db.save_config(self.cfg); self.render_machine_rows(); self.reload_all_stock(); e_val.delete(0, tk.END)
                messagebox.showinfo("Added", "Option added!")
        ttk.Button(right, text="+ Add Option", style="Success.TButton", command=add_opt).pack(anchor="w", pady=10)

if __name__ == "__main__":
    db.init_db()
    r = tk.Tk()
    NobleFloorApp(r)
    r.mainloop()
