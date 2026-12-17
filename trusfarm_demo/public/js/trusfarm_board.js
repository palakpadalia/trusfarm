// Shared renderer for the four TrusFarm dashboards (Owner, Sales and Sourcing, Documents and
// Shipments, Money). Same building blocks as the Control Tower: cards, clickable column / bar /
// donut charts and tables, where every card, bar, slice and row opens the records it counts.
// Data: trusfarm_demo.dashboards.get_board. No figure is typed in here.

frappe.provide("trusfarm");

trusfarm.BOARDS = [
	["owner", "trusfarm-owner", "Owner"],
	["sales", "trusfarm-sales", "Sales and Sourcing"],
	["shipments", "trusfarm-shipments", "Documents and Shipments"],
	["money", "trusfarm-money", "Money"],
];

// The Control Tower's colours (CT_COLORS and its tone chips). Bars cycle through blue, green, violet,
// teal and indigo; its red and amber are kept for late / overdue (always with words) and warnings.
trusfarm.PALETTE = ["#3b82f6", "#10b981", "#8b5cf6", "#14b8a6", "#6366f1"];
trusfarm.TONES = { blue: "#3b82f6", green: "#16a34a", violet: "#7c3aed", teal: "#0d9488", indigo: "#4f46e5", amber: "#d97706", red: "#dc2626" };
trusfarm.CARD_TONES = ["blue", "green", "violet", "teal"];
// the Control Tower's line icons, picked by card
trusfarm.ICONS = {
	box: '<path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4M12 11v10"/>',
	ship: '<path d="M3 15l2 5h14l2-5z"/><path d="M6 15V9h12v6"/><path d="M12 9V4"/>',
	clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
	alert: '<path d="M12 4l9 16H3z"/><path d="M12 10v4"/><path d="M12 17.5v.5"/>',
	users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.5 3.4-5.5 6.5-5.5s5.7 2 6.5 5.5"/><path d="M16 4.5a3.5 3.5 0 010 7M18 14.8c1.8.7 3 2.5 3.5 5.2"/>',
	flow: '<path d="M4 6h16l-6 7v6l-4-2v-4z"/>',
	doc: '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
	receivable: '<path d="M17 7L7 17"/><path d="M7 9v8h8"/>',
	shield: '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
	award: '<circle cx="12" cy="9" r="5"/><path d="M9 13.5L7.5 21 12 18.5 16.5 21 15 13.5"/>',
	sales: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
};
trusfarm.CARD_ICONS = {
	"Open Orders": "sales", "Shipped in Last 30 Days": "ship", Overdue: "clock", "Late Documents": "alert",
	"Open Leads": "users", "Open Inquiries": "flow", "Supplier Replies Pending": "clock", "Quotes Waiting": "doc",
	"Documents Pending": "doc", "Loading Now": "box", "On the Water": "ship",
	"Balance Due": "receivable", "BRC Pending": "shield", "RoDTEP to Claim": "award",
};

trusfarm.make_board = function (wrapper, board, title) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __(title), single_column: true });
	const view = new trusfarm.Board(page, board);
	view.refresh();
	return view;
};

trusfarm.Board = class Board {
	constructor(page, board) {
		this.page = page;
		this.board = board;
		this.body = $(page.body);
		this.body.html(`${trusfarm.Board.styles()}<div class="tb"></div>`);
		this.root = this.body.find(".tb");
		this.page.set_primary_action(__("Refresh"), () => this.refresh(), "refresh");
		this.root.on("click keydown", "[data-act]", (e) => {
			if (e.type === "keydown" && e.key !== "Enter") return;
			e.stopPropagation();
			const act = this.acts[Number($(e.currentTarget).attr("data-act"))];
			act && act();
		});
	}

	refresh() {
		return frappe.xcall("trusfarm_demo.dashboards.get_board", { board: this.board }).then((data) => {
			this.data = data;
			this.render();
		});
	}

	// ---------- helpers ----------

	esc(text) {
		return frappe.utils.escape_html(text == null ? "" : String(text));
	}

	// meta: the route and the number of records it should show (read by the click checks)
	on(fn, meta) {
		this.acts.push(fn);
		const m = meta ? ` data-route="${this.esc(JSON.stringify(meta.route))}" data-count="${meta.count ?? ""}"` : "";
		return `data-act="${this.acts.length - 1}" tabindex="0" role="button"${m}`;
	}

	link(route, count) {
		return this.on(() => this.go(route), { route, count });
	}

	go(route) {
		const [view, target, filters] = route;
		if (view === "New") return frappe.new_doc(target);
		if (view === "Form") return frappe.set_route("Form", target, filters);
		frappe.route_options = filters && Object.keys(filters).length ? filters : null;
		frappe.set_route(view, target);
	}

	// USD and INR are always shown with their code and never added together.
	fmt(value, unit) {
		const v = flt(value);
		if (unit === "usd") return `USD ${v.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
		if (unit === "inr") return `INR ${Math.round(v).toLocaleString("en-IN")}`;
		if (unit === "mt") return `${v.toLocaleString("en-US", { maximumFractionDigits: 2 })} MT`;
		return v.toLocaleString("en-US");
	}

	short(value, unit) {
		const v = flt(value);
		if (unit === "inr" && Math.abs(v) >= 1e5) return `INR ${(v / 1e5).toFixed(2)} L`;
		if (unit === "usd" && Math.abs(v) >= 1e3) return `USD ${(v / 1e3).toFixed(1)}k`;
		return this.fmt(v, unit);
	}

	// ---------- page ----------

	render() {
		this.acts = [];
		const d = this.data;
		const blocks = { charts: (i) => this.chart(d.charts[i]), tables: (i) => this.table(d.tables[i]) };
		const rows = (d.layout || [])
			.map((row) => {
				const items = [];
				for (let i = 0; i < row.length; ) {
					const kind = row[i];
					i += 1;
					while (i < row.length && typeof row[i] === "number") {
						items.push(blocks[kind](row[i]));
						i += 1;
					}
				}
				return `<div class="tb-row tb-row-${items.length}">${items.join("")}</div>`;
			})
			.join("");
		this.root.html(`
			${this.tabs()}
			<div class="tb-head">
				<div class="tb-eyebrow">${this.esc(d.company)} · ${moment(d.as_of).format("dddd, D MMMM YYYY")}</div>
				<h1>${this.esc(__(d.title))}</h1>
			</div>
			<div class="tb-cards">${d.cards.map((c, i) => this.card(c, i)).join("")}</div>
			${rows}
			${d.shortcuts ? this.shortcuts(d.shortcuts) : ""}
		`);
	}

	tabs() {
		const links = trusfarm.BOARDS.map(
			([key, page, label]) =>
				`<a class="tb-tab ${key === this.board ? "tb-tab-on" : ""}" ${this.on(() => frappe.set_route(page))}>${__(label)}</a>`
		).join("");
		return `<nav class="tb-tabs">${links}<a class="tb-tab" ${this.on(() => frappe.set_route("trusfarm-control-tower"))}>${__("Control Tower")}</a></nav>`;
	}

	card(c, i) {
		const tone_name = c.tone === "red" ? "red" : c.tone === "orange" ? "amber" : trusfarm.CARD_TONES[i % trusfarm.CARD_TONES.length];
		const colour = trusfarm.TONES[tone_name];
		const icon = trusfarm.ICONS[trusfarm.CARD_ICONS[c.label] || "box"];
		const value = c.kind === "count" ? this.fmt(c.value) : this.fmt(c.value, c.kind);
		const tone = c.tone === "red" ? "tb-red" : c.tone === "orange" ? "tb-amber" : "";
		return `<div class="tb-card tb-kpi tb-click ${tone}" style="--tb-c:${colour}" ${this.link(c.route, c.count)} title="${this.esc(__("Open the {0} records", [c.count]))}">
			<div class="tb-kpi-label"><span class="tb-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${icon}</svg></span>${this.esc(__(c.label))}</div>
			<div class="tb-kpi-value">${value}</div>
			<div class="tb-kpi-help">${this.esc(__(c.help))}</div>
		</div>`;
	}

	section(title, body, note) {
		return `<section class="tb-card"><h3>${this.esc(__(title))}</h3>${body}${note ? `<div class="tb-note">${this.esc(__(note))}</div>` : ""}</section>`;
	}

	chart(ch) {
		if (!ch.rows.length || ch.rows.every((r) => !r.value)) {
			return this.section(ch.title, `<p class="tb-empty">${this.esc(__(ch.empty || "Nothing to show."))}</p>`);
		}
		const body = ch.type === "donut" ? this.donut(ch) : ch.type === "hbars" ? this.hbars(ch) : this.columns(ch);
		return this.section(ch.title, body, ch.note);
	}

	bar_colour(r, i) {
		return r.tone === "red" ? "var(--tb-red)" : r.tone === "orange" ? "var(--tb-amber)" : trusfarm.PALETTE[i % trusfarm.PALETTE.length];
	}

	columns(ch) {
		const max = Math.max(...ch.rows.map((r) => flt(r.value)), 1);
		const cols = ch.rows
			.map((r, i) => {
				const h = (flt(r.value) / max) * 100;
				return `<div class="tb-col tb-click" ${this.link(r.route, r.count)} title="${this.esc(`${r.label}: ${this.fmt(r.value, ch.unit)}`)}">
					<em>${this.short(r.value, ch.unit)}</em>
					<div class="tb-col-track"><span style="background:${this.bar_colour(r, i)};height:${Math.max(h, r.value ? 2 : 0)}%"></span></div>
					<div class="tb-col-label"><b>${this.esc(__(r.label))}</b>
						${r.note ? `<span class="${r.tone === "red" ? "tb-red-text" : ""}">${this.esc(__(r.note))}</span>` : ""}
						${r.sub ? `<span>${this.esc(r.sub)}</span>` : ""}</div>
				</div>`;
			})
			.join("");
		return `<div class="tb-cols">${cols}</div>`;
	}

	hbars(ch) {
		const max = Math.max(...ch.rows.map((r) => flt(r.value)), 1);
		return `<div class="tb-hbars">${ch.rows
			.map(
				(r, i) => `<div class="tb-hbar tb-click" ${this.link(r.route, r.count)}>
				<div class="tb-hbar-label"><b>${this.esc(__(r.label))}</b>${r.sub ? `<span>${this.esc(r.sub)}</span>` : ""}</div>
				<div class="tb-hbar-track"><span style="background:${this.bar_colour(r, i)};width:${(flt(r.value) / max) * 100}%"></span></div>
				<div class="tb-hbar-value">${this.fmt(r.value, ch.unit)}${r.note ? `<span class="${r.tone === "red" ? "tb-red-text" : ""}">${this.esc(__(r.note))}</span>` : ""}</div>
			</div>`
			)
			.join("")}</div>`;
	}

	donut(ch) {
		const total = ch.rows.reduce((a, r) => a + flt(r.value), 0) || 1;
		const colours = { green: "#10b981", orange: "#d97706", red: "#dc2626" };
		const fill = (r, i) => colours[r.tone] || ["#94a3b8", ...trusfarm.PALETTE][i % (trusfarm.PALETTE.length + 1)];
		const R = 44, C = 2 * Math.PI * R;
		let offset = 0;
		const arcs = ch.rows
			.map((r, i) => {
				const len = (flt(r.value) / total) * C;
				const arc = `<circle cx="60" cy="60" r="${R}" fill="none" stroke="${fill(r, i)}" stroke-width="18"
					stroke-dasharray="${Math.max(len - 1.5, 0)} ${C}" stroke-dashoffset="${-offset}" transform="rotate(-90 60 60)"
					class="tb-click tb-arc" ${this.link(r.route, r.count)}><title>${this.esc(`${r.label}: ${r.value}`)}</title></circle>`;
				offset += len;
				return arc;
			})
			.join("");
		const legend = ch.rows
			.map(
				(r, i) => `<div class="tb-dl tb-click" ${this.link(r.route, r.count)}>
				<i style="background:${fill(r, i)}"></i><div><b>${this.esc(__(r.label))}</b><span>${this.esc(r.sub || "")}</span></div>
				<strong>${this.fmt(r.value, ch.unit)}</strong><em>${Math.round((flt(r.value) / total) * 100)}%</em></div>`
			)
			.join("");
		return `<div class="tb-donut-wrap"><svg class="tb-donut" viewBox="0 0 120 120">${arcs}
			<text x="60" y="58" text-anchor="middle" class="tb-donut-v">${this.fmt(total, ch.unit)}</text>
			<text x="60" y="71" text-anchor="middle" class="tb-donut-l">${__("total")}</text></svg>
			<div class="tb-dlegend">${legend}</div></div>`;
	}

	table(t) {
		if (!t.rows.length) return this.section(t.title, `<p class="tb-empty">${this.esc(__(t.empty))}</p>`);
		const head = `<tr>${t.columns.map((c) => `<th>${this.esc(__(c))}</th>`).join("")}</tr>`;
		const rows = t.rows
			.map(
				(r) => `<tr class="tb-click ${r.tone === "red" ? "tb-row-red" : r.tone === "orange" ? "tb-row-amber" : ""}" ${this.link(r.route, 1)}>
				${r.cells.map((c, i) => `<td class="${i === r.flag ? "tb-flag" : ""}">${i === 0 && r.tone ? '<i class="tb-dot"></i>' : ""}${this.esc(c)}</td>`).join("")}</tr>`
			)
			.join("");
		return this.section(t.title, `<table class="tb-table"><thead>${head}</thead><tbody>${rows}</tbody></table>`);
	}

	shortcuts(list) {
		return `<section class="tb-card tb-shortcuts"><h3>${__("Quick links")}</h3><div>${list
			.map((s) => `<a class="tb-short tb-click" ${this.link(s.route, null)}>${this.esc(__(s.label))} <span>→</span></a>`)
			.join("")}</div></section>`;
	}

	static styles() {
		return `<style>
		.tb { --tb-brand:var(--heading-color, var(--text-color)); --tb-ink:#475569; --tb-blue:#3b82f6; --tb-red:#dc2626; --tb-amber:#d97706; --gap:16px;
			max-width:1440px; margin:0 auto; padding:4px 32px 40px; color:var(--text-color); }
		[data-theme="dark"] .tb { --tb-ink:#94a3b8; }
		.tb h1 { font-size:24px; font-weight:650; margin:2px 0 0; color:var(--tb-brand); letter-spacing:-.01em; }
		.tb h3 { font-size:14px; font-weight:600; margin:0 0 14px; color:var(--tb-brand); }
		.tb-eyebrow { font-size:13px; color:var(--text-muted); }
		.tb-head { margin:14px 0 18px; }
		.tb-tabs { display:flex; gap:4px; flex-wrap:wrap; border-bottom:1px solid var(--border-color); }
		.tb-tab { padding:9px 14px; font-size:13px; color:var(--text-muted); border-bottom:2px solid transparent; margin-bottom:-1px; cursor:pointer; text-decoration:none !important; }
		.tb-tab:hover { color:var(--text-color); } .tb-tab-on { color:var(--tb-blue); border-bottom-color:var(--tb-blue); font-weight:600; }
		.tb-card { background:var(--card-bg); border:1px solid var(--border-color); border-radius:16px; padding:18px; min-width:0; box-shadow:0 1px 2px rgba(16,24,40,.04); }
		.tb-click { cursor:pointer; } .tb-click:focus-visible { outline:2px solid var(--tb-blue); outline-offset:2px; }
		.tb-cards { display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:var(--gap); margin-bottom:var(--gap); }
		.tb-kpi { border-radius:16px; box-shadow:0 1px 2px rgba(16,24,40,.04); transition:box-shadow .15s, transform .15s; }
		.tb-kpi-label { display:flex; align-items:center; gap:10px; }
		.tb-ico { width:30px; height:30px; border-radius:9px; display:inline-flex; align-items:center; justify-content:center; flex:none; color:var(--tb-c); background:color-mix(in srgb, var(--tb-c) 13%, transparent); }
		.tb-ico svg { width:17px; height:17px; }
		.tb-kpi:hover { box-shadow:0 6px 18px rgba(16,24,40,.08); transform:translateY(-1px); }
		.tb-kpi-label { font-size:13px; font-weight:600; color:var(--text-muted); }
		.tb-kpi-value { font-size:28px; font-weight:650; letter-spacing:-.02em; margin:6px 0 4px; color:var(--heading-color, var(--text-color)); white-space:nowrap; }
		.tb-kpi-help { font-size:12px; color:var(--text-muted); line-height:1.4; }
		.tb-kpi.tb-red .tb-kpi-value { color:var(--tb-red); }
		
		.tb-row { display:grid; gap:var(--gap); margin-bottom:var(--gap); }
		.tb-row-1 { grid-template-columns:1fr; } .tb-row-2 { grid-template-columns:repeat(2, minmax(0,1fr)); } .tb-row-3 { grid-template-columns:repeat(3, minmax(0,1fr)); }
		.tb-note { font-size:12px; color:var(--text-muted); margin-top:12px; }
		.tb-empty { font-size:13px; color:var(--text-muted); margin:8px 0; }
		.tb-fill { background:var(--tb-ink); } .tb-fill-red { background:var(--tb-red); } .tb-fill-amber { background:var(--tb-amber); }
		.tb-red-text { color:var(--tb-red) !important; font-weight:600; }
		.tb-cols { display:flex; gap:8px; height:220px; }
		.tb-col { flex:1; min-width:0; display:flex; flex-direction:column; align-items:center; border-radius:8px; padding:4px 2px 0; }
		.tb-col:hover { background:var(--control-bg); }
		.tb-col em { font-style:normal; font-size:12px; font-weight:600; white-space:nowrap; }
		.tb-col-track { flex:1; width:58%; display:flex; align-items:flex-end; border-bottom:1px solid var(--border-color); margin-top:4px; }
		.tb-col-track span { display:block; width:100%; border-radius:5px 5px 0 0; }
		.tb-col-label { text-align:center; padding:6px 0 2px; min-height:56px; line-height:1.25; }
		.tb-col-label b { display:block; font-size:12px; font-weight:600; } .tb-col-label span { display:block; font-size:11px; color:var(--text-muted); }
		.tb-hbars { display:flex; flex-direction:column; gap:2px; }
		.tb-hbar { display:grid; grid-template-columns:minmax(120px,1.2fr) 2fr minmax(90px,auto); gap:12px; align-items:center; padding:7px 8px; margin:0 -8px; border-radius:8px; }
		.tb-hbar:hover { background:var(--control-bg); }
		.tb-hbar-label { min-width:0; } .tb-hbar-label b { display:block; font-size:12.5px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
		.tb-hbar-label span { font-size:11px; color:var(--text-muted); }
		.tb-hbar-track { height:12px; background:var(--control-bg); border-radius:99px; overflow:hidden; } .tb-hbar-track span { display:block; height:100%; border-radius:99px; }
		.tb-hbar-value { font-size:12.5px; font-weight:600; text-align:right; white-space:nowrap; } .tb-hbar-value span { display:block; font-size:11px; }
		.tb-donut-wrap { display:flex; align-items:center; gap:24px; }
		.tb-donut { width:190px; height:190px; flex:none; } .tb-arc:hover { stroke-width:22; }
		.tb-donut-v { font-size:13px; font-weight:700; fill:var(--heading-color, var(--text-color)); } .tb-donut-l { font-size:8px; fill:var(--text-muted); }
		.tb-dlegend { flex:1; min-width:0; }
		.tb-dl { display:grid; grid-template-columns:12px 1fr auto 44px; gap:10px; align-items:center; padding:9px 8px; margin:0 -8px; border-radius:10px; }
		.tb-dl:hover { background:var(--control-bg); } .tb-dl > i { width:12px; height:12px; border-radius:3px; }
		.tb-dl b { display:block; font-size:13.5px; } .tb-dl span { font-size:11.5px; color:var(--text-muted); }
		.tb-dl strong { font-size:14px; } .tb-dl em { font-style:normal; font-size:12px; color:var(--text-muted); text-align:right; }
		.tb-table { width:100%; border-collapse:collapse; font-size:13px; }
		.tb-table th { text-align:left; font-weight:500; font-size:11.5px; color:var(--text-muted); padding:6px 8px; border-bottom:1px solid var(--border-color); }
		.tb-table td { padding:9px 8px; border-bottom:1px solid var(--border-color); vertical-align:top; line-height:1.4; } .tb-table td.tb-flag { white-space:nowrap; }
		.tb-table tr:last-child td { border-bottom:0; } .tb-table tbody tr:hover { background:var(--control-bg); }
		.tb-dot { display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:8px; vertical-align:1px; }
		.tb-row-red .tb-dot { background:var(--tb-red); } .tb-row-red .tb-flag { color:var(--tb-red); font-weight:600; }
		.tb-row-amber .tb-dot { background:var(--tb-amber); } .tb-row-amber .tb-flag { color:var(--tb-amber); font-weight:600; }
		.tb-shortcuts > div { display:flex; flex-wrap:wrap; gap:10px; }
		.tb-short { padding:9px 14px; border:1px solid var(--border-color); border-radius:10px; font-size:13px; font-weight:500; color:var(--text-color); text-decoration:none !important; }
		.tb-short:hover { border-color:var(--tb-blue); color:var(--tb-blue); } .tb-short span { color:var(--text-muted); }
		@media (max-width:1100px) { .tb-cards { grid-template-columns:repeat(2, minmax(0,1fr)); } .tb-row-2, .tb-row-3 { grid-template-columns:1fr; } }
		@media (max-width:640px) { .tb { padding:4px 12px 32px; } .tb-cards { grid-template-columns:1fr; } }
		</style>`;
	}
};
