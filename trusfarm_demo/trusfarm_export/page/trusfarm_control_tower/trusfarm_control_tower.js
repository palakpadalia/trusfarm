frappe.pages["trusfarm-control-tower"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Control Tower"),
		single_column: true,
	});
	frappe.trusfarm_control_tower = new trusfarm.ControlTower(page);
};

frappe.pages["trusfarm-control-tower"].on_page_show = function () {
	frappe.trusfarm_control_tower && frappe.trusfarm_control_tower.refresh();
};

frappe.provide("trusfarm");

const CT_METHOD = "trusfarm_demo.control_tower.get_data";
const CT_COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#8b5cf6", "#ef4444", "#14b8a6", "#6366f1"];

// Simple line icons, drawn in the colour of their chip.
const CT_ICONS = {
	sales: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
	cash: '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18"/><circle cx="16" cy="14.5" r="1.2"/>',
	receivable: '<path d="M17 7L7 17"/><path d="M7 9v8h8"/>',
	payable: '<path d="M7 17L17 7"/><path d="M9 7h8v8"/>',
	margin: '<path d="M19 5L5 19"/><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>',
	dso: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M9 3h6"/>',
	alert: '<path d="M12 4l9 16H3z"/><path d="M12 10v4"/><path d="M12 17.5v.5"/>',
	gst: '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
	award: '<circle cx="12" cy="9" r="5"/><path d="M9 13.5L7.5 21 12 18.5 16.5 21 15 13.5"/>',
	shield: '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
	ship: '<path d="M3 15l2 5h14l2-5z"/><path d="M6 15V9h12v6"/><path d="M12 9V4"/>',
	forex: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"/>',
	box: '<path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4M12 11v10"/>',
	chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
	users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.5 3.4-5.5 6.5-5.5s5.7 2 6.5 5.5"/><path d="M16 4.5a3.5 3.5 0 010 7M18 14.8c1.8.7 3 2.5 3.5 5.2"/>',
	flow: '<path d="M4 6h16l-6 7v6l-4-2v-4z"/>',
	globe: '<circle cx="12" cy="12" r="9"/><path d="M3.5 9h17M3.5 15h17M12 3a14 14 0 010 18M12 3a14 14 0 000 18"/>',
	clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
};

trusfarm.ControlTower = class ControlTower {
	constructor(page) {
		this.page = page;
		this.body = $(page.body);
		this.body.html(`${this.styles()}<div class="ct"></div>`);
		this.root = this.body.find(".ct");
		this.page.set_primary_action(__("Refresh"), () => this.refresh(), "refresh");
		// one delegated handler: every clickable element carries data-act = index into this.acts
		this.root.on("click", "[data-act]", (e) => {
			e.stopPropagation();
			const act = this.acts[Number($(e.currentTarget).attr("data-act"))];
			act && act();
		});
	}

	refresh() {
		frappe.xcall(CT_METHOD).then((data) => {
			this.data = data;
			this.render();
		});
	}

	// ---------- helpers ----------

	inr(value) {
		const v = flt(value);
		const abs = Math.abs(v);
		const trim = (n, d) => n.toFixed(d).replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");
		if (abs >= 1e7) return `₹${trim(v / 1e7, 2)} Cr`;
		if (abs >= 1e5) return `₹${trim(v / 1e5, 1)} L`;
		return `₹${Math.round(v).toLocaleString("en-IN")}`;
	}

	lakh(value) {
		return this.inr(flt(value) * 1e5);
	}

	esc(text) {
		return frappe.utils.escape_html(text == null ? "" : String(text));
	}

	days_left(date) {
		return moment(date).startOf("day").diff(moment(this.data.as_of).startOf("day"), "days");
	}

	icon(name, tone) {
		return `<span class="ct-ico ct-tone-${tone}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor"
			stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${CT_ICONS[name]}</svg></span>`;
	}

	// Registers a click action and returns the attribute that triggers it.
	on(fn) {
		this.acts.push(fn);
		return `data-act="${this.acts.length - 1}" tabindex="0" role="button"`;
	}

	// A click on a number opens its detail rows, with a button to the live list or report.
	detail(opts) {
		return this.on(() => this.open_detail(opts));
	}

	open_detail({ title, columns, rows, route, note }) {
		{
			const money = (cell) => (typeof cell === "number" ? this.inr(cell) : this.esc(cell));
			const table = rows && rows.length
				? `<table class="ct-dtable"><thead><tr>${columns.map((c) => `<th>${this.esc(c)}</th>`).join("")}</tr></thead>
					<tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${money(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`
				: `<p class="text-muted">${__("Nothing to show.")}</p>`;
			const dialog = new frappe.ui.Dialog({
				title,
				size: "large",
				fields: [{ fieldtype: "HTML", fieldname: "body" }],
				// name the button after where it goes: a list of records or a report
				primary_action_label: route ? (route[0] === "query-report" ? __("Open report") : __("View full list")) : null,
				primary_action: route
					? () => {
							dialog.hide();
							this.go(route);
					  }
					: null,
			});
			dialog.fields_dict.body.$wrapper.html(
				`${note ? `<p class="ct-dnote">${this.esc(note)}</p>` : ""}${table}
				`
			);
			dialog.show();
		}
	}

	go(route) {
		const [view, target, filters] = route;
		if (view === "Form") {
			frappe.set_route("Form", target, filters);
			return;
		}
		frappe.route_options = filters || {};
		frappe.set_route(view, target);
	}

	card(icon, tone, title, body, opts = {}) {
		return `<section class="ct-card ${opts.cls || ""}">
			<header>${this.icon(icon, tone)}<h3>${title}</h3>${opts.right || ""}</header>${body}</section>`;
	}

	// ---------- page ----------

	render() {
		this.acts = [];
		const d = this.data;
		this.root.html(`
			${this.header()}
			<div class="ct-kpis">${d.kpis.map((k) => this.kpi(k)).join("")}</div>
			<div class="ct-row ct-row-21">
				<div class="ct-stackcol">${this.sales_card()}
					<div class="ct-row ct-row-3 ct-row-in">${this.realisation_card()}${this.govt_card()}${this.stock_card()}</div></div>
				${this.actions_card()}</div>
			<h2 class="ct-section">${__("Money")}</h2>
			<div class="ct-row ct-row-cash">${this.cash_card()}${this.receivables_card()}${this.gst_card()}</div>
			<h2 class="ct-section">${__("Exports")}</h2>
			<div class="ct-row">${this.shipments_card()}</div>
			<div class="ct-row ct-row-2">${this.funnel_card()}${this.markets_card()}</div>
		`);
	}

	header() {
		const d = this.data;
		const ring = 2 * Math.PI * 22;
		return `<div class="ct-head">
			<div>
				<div class="ct-eyebrow">${this.esc(d.company)} · ${moment(d.as_of).format("dddd, D MMMM YYYY")}</div>
				<h1>${__("How the business is doing today")}</h1>
			</div>
			<div class="ct-head-right">
				<div class="ct-health" title="${this.esc((d.health.reasons || []).join("; ") || __("No open risks"))}">
					<svg viewBox="0 0 52 52"><circle cx="26" cy="26" r="22" class="ct-ring-bg"/>
					<circle cx="26" cy="26" r="22" class="ct-ring" stroke-dasharray="${(ring * d.health.score) / 100} ${ring}"
						transform="rotate(-90 26 26)"/></svg>
					<b>${d.health.score}</b>
					<div><span>${__("Overall")}</span><strong>${this.esc(d.health.label)}</strong></div>
				</div>
			</div>
		</div>`;
	}

	kpi(k) {
		const tones = { sales: "blue", cash: "green", receivable: "amber", payable: "violet", margin: "teal", dso: "red" };
		const good = k.good_when === "up" ? k.change >= 0 : k.change <= 0;
		const unit = k.change_unit ? ` ${k.change_unit}` : "%";
		const value = k.value_text || this.inr(k.value);
		const click = k.rows
			? this.detail({ title: k.rows_title, columns: k.columns, rows: k.rows, route: k.route })
			: this.on(() => this.go(k.route));
		return `<div class="ct-card ct-kpi ct-click" ${click}>
			<header>${this.icon(k.key, tones[k.key])}<h3>${__(k.label)}</h3></header>
			<div class="ct-kpi-value"><div class="ct-big">${value}</div>
				${k.change == null ? "" : `<span class="ct-change ${good ? "ct-good" : "ct-bad"}">${k.change >= 0 ? "▲" : "▼"} ${Math.abs(k.change)}${unit}</span>`}</div>
			${k.progress != null ? `<div class="ct-progress"><span style="width:${Math.min(k.progress, 100)}%"></span></div>` : ""}
			<div class="ct-note ${k.tone === "warn" ? "ct-warn" : ""}">${this.esc(k.line)}</div>
		</div>`;
	}

	// Sales and expense bars per month, dashed line for last year's sales.
	sales_card() {
		const t = this.data.sales_trend;
		const profit = t.year_so_far - t.expenses_so_far;
		return this.card(
			"chart",
			"blue",
			__("Sales and expenses by month"),
			`<div class="ct-trend-head">
				<div><span>${__("Sales this year")}</span><b>${this.inr(t.year_so_far)}</b></div>
				<div><span>${__("Expenses this year")}</span><b>${this.inr(t.expenses_so_far)}</b></div>
				<div><span>${__("Profit this year")}</span><b class="${profit >= 0 ? "ct-good-text" : "ct-bad-text"}">${this.inr(profit)}</b></div>
				<div><span>${__("Sales vs last year")}</span>${t.vs_last_year == null ? `<b class="text-muted">—</b>` : `<b class="${t.vs_last_year >= 0 ? "ct-good-text" : "ct-bad-text"}">${t.vs_last_year >= 0 ? "▲" : "▼"} ${Math.abs(t.vs_last_year)}%</b>`}</div>
			</div>
			${this.sales_chart()}
			<div class="ct-legend"><span><i style="background:#3b82f6"></i>${__("Sales")}</span>
				<span><i style="background:#f87171"></i>${__("Expenses")}</span>
				${t.has_last_year ? `<span><i style="background:#94a3b8"></i>${__("Sales last year")}</span>` : ""}
				<span class="ct-hint-inline">${__("Click a month to see its numbers")}</span></div>`
		);
	}

	// Drawn as SVG (not frappe.Chart) so every month is a reliable click target.
	sales_chart() {
		const t = this.data.sales_trend;
		const W = 900, H = 250, left = 44, right = 12, top = 12, bottom = 28;
		const all = [...t.actual_l, ...t.expense_l, ...t.last_year_l].filter((v) => v != null);
		const step = 100;
		const ymax = Math.max(Math.ceil(Math.max(...all, 1) / step) * step, step);
		const slot = (W - left - right) / t.labels.length;
		const cx = (i) => left + slot * i + slot / 2;
		const y = (v) => top + (1 - v / ymax) * (H - top - bottom);
		const ticks = [];
		for (let v = 0; v <= ymax; v += step) {
			ticks.push(`<line x1="${left}" x2="${W - right}" y1="${y(v)}" y2="${y(v)}" class="ct-svg-grid"/>
				<text x="${left - 8}" y="${y(v) + 4}" text-anchor="end" class="ct-svg-axis">${v ? this.lakh(v).replace("₹", "") : "0"}</text>`);
		}
		const line = (vals, cls) =>
			`<polyline class="${cls}" points="${vals.map((v, i) => `${cx(i)},${y(v)}`).join(" ")}"/>
			${vals.map((v, i) => `<circle class="${cls}-dot" cx="${cx(i)}" cy="${y(v)}" r="3"/>`).join("")}`;
		const months = t.labels
			.map((m, i) => {
				const actual = t.actual_l[i];
				const expense = t.expense_l[i];
				const last = t.last_year_l[i];
				const rows = actual != null
					? [
							[__("Sales"), actual * 1e5],
							[__("Expenses"), expense * 1e5],
							[__("Profit"), (actual - expense) * 1e5],
							...(t.has_last_year ? [[__("Sales same month last year"), last * 1e5],
								[__("Sales change"), last ? `${actual >= last ? "+" : ""}${Math.round(((actual - last) / last) * 100)}%` : "—"]] : []),
					  ]
					: [[__("Sales"), __("Month not started")]];
				const click = this.detail({ title: __("{0}: sales and expenses", [m]), columns: [__("Measure"), __("Value")], rows,
					route: ["query-report", "Profit and Loss Statement", {}] });
				// two bars side by side: sales on the left, expenses on the right
				const bw = slot * 0.3;
				const bar = (v, x, cls) => (v ? `<rect x="${x}" y="${y(v)}" width="${bw}" height="${y(0) - y(v)}" rx="3" class="${cls}"/>` : "");
				return `<g class="ct-svg-month" ${click}>
					<rect x="${left + slot * i}" y="${top}" width="${slot}" height="${H - top - bottom}" class="ct-svg-hit"/>
					${bar(actual, cx(i) - bw - 1.5, "ct-svg-bar")}${bar(expense, cx(i) + 1.5, "ct-svg-exp")}
					<text x="${cx(i)}" y="${H - 8}" text-anchor="middle" class="ct-svg-axis">${m}</text>
					<title>${m}: ${__("sales")} ${actual ? this.lakh(actual) : "—"}, ${__("expenses")} ${expense ? this.lakh(expense) : "—"}</title></g>`;
			})
			.join("");
		return `<svg class="ct-svg" viewBox="0 0 ${W} ${H}">${ticks.join("")}${months}${t.has_last_year ? line(t.last_year_l, "ct-svg-ly") : ""}</svg>
			<div class="ct-note">${this.esc(t.expense_note || "")}</div>`;
	}

	actions_card() {
		const rows = this.data.actions
			.map(
				(a) => `<li class="ct-click" ${this.on(() => this.go(a.route))}>
				<i class="ct-dot ct-dot-${a.tone}"></i><span>${this.esc(a.text)}</span>
				<em class="ct-act-chip ct-act-${a.tone}">${this.esc(a.chip)}</em></li>`
			)
			.join("");
		return this.card("alert", "red", __("To do today"), rows ? `<ul class="ct-actions">${rows}</ul>` : `<p class="ct-note">${__("Nothing urgent today.")}</p>`);
	}

	// Stacked bars: each customer's balance split by how late it is.
	receivables_card() {
		const r = this.data.receivables;
		const colors = ["#10b981", "#f59e0b", "#f97316", "#ef4444"];
		const total_of = (row) => row.values_l.reduce((a, b) => a + b, 0);
		const max = Math.max(...r.rows.map(total_of), 0.01);
		const total = r.rows.reduce((a, row) => a + total_of(row), 0);
		const rows = r.rows
			.map((row) => {
				const sum = total_of(row);
				const segs = row.values_l
					.map((v, i) => (v ? `<span style="width:${(v / max) * 100}%;background:${colors[i]}" title="${r.buckets[i]}: ${this.lakh(v)}"></span>` : ""))
					.join("");
				const click = this.detail({
					title: row.customer,
					columns: [__("Status"), __("Amount")],
					rows: r.buckets.map((b, i) => [b, row.values_l[i] * 1e5]),
					route: ["query-report", "Accounts Receivable", {}],
				});
				return `<div class="ct-stackrow ct-click" ${click}>
					<div class="ct-stack-label"><b>${this.esc(row.customer)}</b><span>${this.esc(row.country)}</span></div>
					<div class="ct-stack">${segs}</div><div class="ct-stack-total">${this.lakh(sum)}</div></div>`;
			})
			.join("");
		const legend = r.buckets.map((b, i) => `<span><i style="background:${colors[i]}"></i>${b}</span>`).join("");
		return this.card(
			"users",
			"amber",
			__("Who owes us money"),
			`<div class="ct-big">${this.lakh(total)}</div><div class="ct-note">${__("Green is on time, red is very late")}</div>
			<div class="ct-stacks">${rows}</div><div class="ct-legend">${legend}</div>`
		);
	}

	// Waterfall: today's cash, what comes in and goes out, cash at the end.
	cash_card() {
		const steps = this.data.cash_plan.steps_l;
		let running = 0;
		const bars = steps.map(([label, v, kind, note]) => {
			let low, high;
			if (kind === "start" || kind === "end") {
				low = Math.min(0, v); high = Math.max(0, v); running = v;
			} else {
				low = Math.min(running, running + v); high = Math.max(running, running + v); running += v;
			}
			return { label, v, kind, note, low, high, level: running };
		});
		const step = 100;
		const ymax = Math.max(Math.ceil((Math.max(...bars.map((b) => b.high), 1) * 1.12) / step) * step, step);
		const pos = (v) => (v / ymax) * 100;
		const grid = [];
		for (let v = step; v <= ymax; v += step) {
			grid.push(`<div class="ct-wf-grid" style="bottom:${pos(v)}%"><span>${this.lakh(v).replace("₹", "")}</span></div>`);
		}
		const cols = bars
			.map((b, i) => {
				const click = this.detail({
					title: b.label,
					columns: [__("Item"), __("Amount")],
					rows: [[b.note, Math.abs(b.v) * 1e5]],
					route: b.kind === "out" ? ["query-report", "Accounts Payable", {}] : ["query-report", "Accounts Receivable", {}],
				});
				const sign = b.kind === "out" ? "−" : b.kind === "in" ? "+" : "";
				// dotted connector from this bar's level to the next bar
				const link = i < bars.length - 1 ? `<i class="ct-wf-link" style="bottom:${pos(b.level)}%"></i>` : "";
				return `<div class="ct-wf-col ct-click" ${click} title="${this.esc(b.note)}">
					<div class="ct-wf-track">${link}<span class="ct-wf-${b.kind}" style="bottom:${pos(b.low)}%;height:${pos(b.high - b.low)}%"></span>
					<em class="ct-wf-v-${b.kind}" style="bottom:${pos(b.high)}%">${sign}${this.lakh(Math.abs(b.v))}</em></div>
					<div class="ct-wf-label">${this.esc(b.label)}</div></div>`;
			})
			.join("");
		const total_in = bars.filter((b) => b.kind === "in").reduce((a, b) => a + b.v, 0);
		const total_out = bars.filter((b) => b.kind === "out").reduce((a, b) => a - b.v, 0);
		const start = steps[0][1], end = steps[steps.length - 1][1];
		const net = end - start;
		return this.card(
			"cash",
			"green",
			__("Cash for the next 30 days"),
			`<div class="ct-cash-sum">
				<div><span>${__("In bank after 30 days")}</span><b>${this.lakh(end)}</b>
					<em class="${net >= 0 ? "ct-good-text" : "ct-bad-text"}">${net >= 0 ? "▲" : "▼"} ${this.lakh(Math.abs(net))} ${__("vs today")}</em></div>
				<div class="ct-cash-in"><span>${__("Coming in")}</span><b>+${this.lakh(total_in)}</b></div>
				<div class="ct-cash-out"><span>${__("Going out")}</span><b>−${this.lakh(total_out)}</b></div>
			</div>
			<div class="ct-wf"><div class="ct-wf-grids">${grid.join("")}</div>${cols}</div>`
		);
	}

	// GST under LUT: exports carry no IGST; GST paid to suppliers (0.1% merchant-export rate) is input credit.
	gst_card() {
		const g = this.data.gst;
		const max = Math.max(...g.history.map((h) => h[1]), 1);
		const cols = g.history
			.map(([m, v], i) => {
				const last = i === g.history.length - 1;
				const click = this.detail({ title: __("GST paid to suppliers, {0}", [m]), columns: [__("Month"), __("GST")], rows: [[m, v]], route: g.route });
				return `<div class="ct-igst-col ct-click" ${click}><em>${this.inr(v).replace("₹", "")}</em>
					<span style="height:${(v / max) * 100}%" class="${last ? "ct-igst-now" : ""}"></span><b>${m}</b></div>`;
			})
			.join("");
		const filings = g.filings
			.map(([name, date]) => `<span class="ct-chip">${name} ${__("by")} ${moment(date).format("D MMM")}</span>`)
			.join("");
		const rows = [
			[__("IGST charged on export invoices (LUT, zero-rated)"), g.on_exports],
			[__("GST paid to suppliers this month (0.1% rate)"), g.paid_this_month],
			[__("GST credit available"), g.credit],
		];
		return this.card(
			"gst",
			"teal",
			__("GST for {0}", [g.month]),
			`<div class="ct-gst-sum ct-click" ${this.detail({ title: __("GST for {0}", [g.month]), columns: [__("Item"), __("Amount")], rows, route: g.route,
				note: __("Exports go under LUT, so no IGST is charged. Goods are bought at the 0.1% merchant-export rate; that GST is input credit.") })}>
				<div><span>${__("IGST on exports (LUT)")}</span><b>${this.inr(g.on_exports)}</b></div>
				<div><span>${__("GST paid to suppliers this month")}</span><b>${this.inr(g.paid_this_month)}</b></div>
				<div class="ct-gst-total"><span>${__("GST credit available")}</span><b class="ct-good-text">${this.inr(g.credit)}</b></div>
			</div>
			<div class="ct-sub">${__("GST paid to suppliers, last 6 months")}</div>
			<div class="ct-igst">${cols}</div>
			<div class="ct-chips">${filings}</div>`
		);
	}

	// Columns: export money still abroad, by how long since shipping. RBI limit is 9 months.
	realisation_card() {
		const r = this.data.realisation;
		const max = Math.max(...r.values_l, 1);
		const total = r.values_l.reduce((a, b) => a + b, 0);
		const tones = ["#3b82f6", "#3b82f6", "#f59e0b", "#ef4444"];
		const cols = r.buckets
			.map((b, i) => {
				const click = this.detail({
					title: __("Export money not received: {0}", [b]),
					columns: [__("Invoice"), __("Customer"), __("Shipped"), __("Amount")],
					rows: r.invoices[i].map(([inv, cust, date, l]) => [inv, cust, date, l * 1e5]),
					route: ["query-report", "Accounts Receivable", {}],
				});
				return `<div class="ct-col ct-click" ${click}>
					<em>${this.lakh(r.values_l[i])}</em>
					<div class="ct-col-track"><span style="height:${(r.values_l[i] / max) * 100}%;background:${tones[i]}"></span></div>
					<div class="ct-col-label">${b}</div></div>`;
			})
			.join("");
		const over = r.values_l[3];
		return this.card(
			"clock",
			"blue",
			__("Export money still to come in"),
			`<div class="ct-big">${this.lakh(total)}</div>
			<div class="ct-note ${over ? "ct-bad-text" : ""}">${over ? __("Some money is past the RBI 9-month limit") : __("Nothing past the RBI 9-month limit")}</div>
			<div class="ct-cols">${cols}</div>`
		);
	}

	// Progress list: government money due vs already received this year.
	govt_card() {
		const rows = this.data.govt_money;
		const total = rows.reduce((a, r) => a + r.due_l, 0);
		const list = rows
			.map((r) => {
				const pct = r.received_l + r.due_l ? Math.round((r.received_l / (r.received_l + r.due_l)) * 100) : 0;
				return `<div class="ct-govt ct-click" ${this.on(() => this.go(r.route))}>
					<div class="ct-govt-top"><b>${this.esc(r.name)}</b><span>${this.lakh(r.due_l)} ${__("due")}</span></div>
					<div class="ct-split-bar"><span style="width:${pct}%"></span></div>
					<div class="ct-govt-sub"><span class="ct-dot ct-dot-${r.tone}"></span>${this.esc(r.note)}
						<em>${this.lakh(r.received_l)} ${__("received")}</em></div>
				</div>`;
			})
			.join("");
		return this.card(
			"award",
			"amber",
			__("Money due from government"),
			`<div class="ct-big">${this.lakh(total)}</div><div class="ct-note">${__("refunds and export benefits not yet received")}</div>${list}`
		);
	}

	// Timeline: each shipment from loading to arrival, with today marked.
	shipments_card() {
		const s = this.data.shipments;
		const t = (d) => moment(d).valueOf();
		// axis runs from the 1st of the first month to the end of the last month
		const lo = moment(Math.min(...s.rows.map((r) => t(r.start)))).startOf("month").valueOf();
		const hi = moment(Math.max(...s.rows.map((r) => t(r.end)))).endOf("month").valueOf();
		const x = (d) => ((t(d) - lo) / (hi - lo)) * 100;
		const today = x(this.data.as_of);
		const colors = { Late: "#ef4444", "At sea": "#3b82f6", Arrived: "#10b981", Loading: "#f59e0b", Booked: "#94a3b8" };
		if (!s.rows.length) {
			return this.card("ship", "blue", __("Shipments on the way"), `<p class="ct-note">${__("No shipment is on the way.")}</p>`);
		}
		const months = [];
		const lines = [];
		for (let m = moment(lo); m.valueOf() < hi; m.add(1, "month")) {
			const mid = moment(m).add(15, "days");
			months.push(`<span style="left:${x(mid)}%">${m.format("MMM YYYY")}</span>`);
			if (m.valueOf() > lo) lines.push(`<i style="left:${x(m)}%"></i>`);
		}
		const rows = s.rows
			.map((r) => {
				const click = this.detail({
					title: `${r.name} · ${r.buyer}`,
					columns: [__("Detail"), __("Value")],
					rows: [[__("Status"), __(r.status)], [__("Going to"), r.to], [__("Leaves / left"), moment(r.start).format("D MMM YYYY")],
						[__("Arrives"), moment(r.end).format("D MMM YYYY")], [__("Containers"), String(r.containers)], [__("Value"), r.value_l * 1e5]],
					route: s.route,
				});
				return `<div class="ct-tl-row ct-click" ${click}>
					<div class="ct-tl-label"><b>${this.esc(r.buyer)}</b><span>${this.esc(r.name)} · ${this.esc(r.to)}</span></div>
					<div class="ct-tl-track">${lines.join("")}<span style="left:${x(r.start)}%;width:${Math.max(x(r.end) - x(r.start), 2)}%;background:${colors[r.status]}">
						${this.esc(__(r.status))}</span></div>
					<div class="ct-tl-value">${this.lakh(r.value_l)}</div></div>`;
			})
			.join("");
		const legend = Object.entries(colors).map(([k, v]) => `<span><i style="background:${v}"></i>${__(k)}</span>`).join("");
		return this.card(
			"ship",
			"blue",
			__("Shipments on the way"),
			`<div class="ct-tl">
				<div class="ct-tl-axis"><div></div><div class="ct-tl-months">${months.join("")}<b style="left:${today}%">${__("Today")}</b></div><div></div></div>
				<div class="ct-tl-body"><i class="ct-tl-today" style="--x:${today}"></i>${rows}</div>
			</div>
			<div class="ct-legend">${legend}</div>`,
			{ right: s.on_time == null ? "" : `<span class="ct-chip ${s.on_time >= 80 ? "ct-chip-good" : ""}">${s.on_time}% ${__("arrived on time, last 90 days")}</span>` }
		);
	}

	// Funnel: enquiries to shipments.
	funnel_card() {
		const f = this.data.funnel;
		const max = Math.max(f[0].count, 1);
		const steps = f
			.map((s, i) => {
				const width = 40 + (s.count / max) * 60;
				const next = f[i + 1];
				return `<div class="ct-fn-step ct-click" ${this.on(() => this.go(s.route))}>
					<div class="ct-fn-bar" style="width:${width}%;background:${CT_COLORS[i]}"><b>${s.count}</b> ${this.esc(__(s.stage))}</div>
					${s.value_l ? `<div class="ct-fn-value">${this.lakh(s.value_l)}</div>` : ""}
				</div>${next && s.count ? `<div class="ct-fn-rate">${Math.round((next.count / s.count) * 100)}% ${__("move on")}</div>` : ""}`;
			})
			.join("");
		return this.card("flow", "violet", __("Sales pipeline, last 90 days"), `<div class="ct-fn">${steps}</div>`);
	}

	// Bullet bars: stock against the minimum we want to keep.
	stock_card() {
		const rows = this.data.stock
			.map((s) => {
				const low = s.qty < s.min;
				return `<div class="ct-bullet ct-click" ${this.on(() => this.go(["query-report", "Stock Balance", { item_code: s.item_code }]))}>
					<div class="ct-bullet-top"><span>${this.esc(s.item)}</span><b class="${low ? "ct-bad-text" : ""}">${s.qty} t</b></div>
					<div class="ct-bullet-track"><i class="ct-bullet-zone" style="width:${(s.min / s.max) * 100}%"></i>
						<span class="${low ? "ct-bullet-low" : ""}" style="width:${Math.min((s.qty / s.max) * 100, 100)}%"></span>
						<em style="left:${(s.min / s.max) * 100}%"></em></div>
					<div class="ct-bullet-sub">${low ? __("Below minimum of {0} t, reorder now", [s.min]) : s.min ? __("Minimum {0} t", [s.min]) : __("Held for an export order")}</div>
				</div>`;
			})
			.join("");
		return this.card(
			"box",
			"violet",
			__("Stock in warehouse"),
			`<div class="ct-big">${this.inr(this.data.stock_value)}</div><div class="ct-note">${__("Merchant export: goods are bought for an order and shipped out")}</div>${rows || `<p class="ct-note">${__("No stock on hand.")}</p>`}`
		);
	}

	// Donut: share of export sales by country, legend with value and change on last year.
	markets_card() {
		const m = [...this.data.markets].sort((a, b) => b.value_l - a.value_l);
		const total = Math.max(m.reduce((a, r) => a + r.value_l, 0), 0.01);
		const click_for = (r) => {
			const share = Math.round((r.value_l / total) * 100);
			return this.detail({
				title: __("Sales to {0} this year", [r.name]),
				columns: [__("Measure"), __("Value")],
				rows: [[__("Sales"), r.value_l * 1e5], [__("Share of exports"), `${share}%`], [__("Buyers"), String(r.buyers)],
					[__("vs last year"), r.change == null ? "—" : `${r.change >= 0 ? "+" : ""}${r.change}%`]],
				route: ["query-report", "Sales Analytics", {}],
			});
		};
		// ring in a 120 x 120 box; the hole (r 31) leaves room for the total in the middle
		const r = 44, c = 2 * Math.PI * r;
		let offset = 0;
		const arcs = m
			.map((row, i) => {
				const len = (row.value_l / total) * c;
				const arc = `<circle cx="60" cy="60" r="${r}" fill="none" stroke="${CT_COLORS[i]}" stroke-width="18"
					stroke-dasharray="${Math.max(len - 2, 0)} ${c}" stroke-dashoffset="${-offset}" transform="rotate(-90 60 60)"
					class="ct-click ct-donut-arc" ${click_for(row)}><title>${this.esc(row.name)}: ${this.lakh(row.value_l)}</title></circle>`;
				offset += len;
				return arc;
			})
			.join("");
		const legend = m
			.map((row, i) => `<div class="ct-dl ct-click" ${click_for(row)}>
				<i style="background:${CT_COLORS[i]}"></i>
				<div class="ct-dl-name"><b>${this.esc(row.name)}</b><span>${this.lakh(row.value_l)}</span></div>
				<div class="ct-dl-share"><b>${Math.round((row.value_l / total) * 100)}%</b>
					${row.change == null ? "" : `<span class="${row.change >= 0 ? "ct-good-text" : "ct-bad-text"}">${row.change >= 0 ? "▲" : "▼"} ${Math.abs(row.change)}%</span>`}</div>
			</div>`)
			.join("");
		return this.card(
			"globe",
			"blue",
			__("Where we sell"),
			`<div class="ct-note">${__("Export sales this year, by country")}</div>
			<div class="ct-donut-wrap">
				<svg class="ct-donut" viewBox="0 0 120 120">${arcs}
					<text x="60" y="58" text-anchor="middle" class="ct-donut-v">${this.lakh(total)}</text>
					<text x="60" y="71" text-anchor="middle" class="ct-donut-l">${__("total")}</text></svg>
				<div class="ct-donut-legend">${legend}</div>
			</div>`
		);
	}

	styles() {
		return `<style>
		.ct { --gap:16px; max-width:1440px; margin:0 auto; padding:8px 32px 40px; color:var(--text-color); }
		.ct h1 { font-size:24px; font-weight:650; margin:2px 0 0; color:var(--heading-color, var(--text-color)); letter-spacing:-.01em; }
		.ct h3 { font-size:14px; font-weight:600; margin:0; color:var(--heading-color, var(--text-color)); flex:1; }
		.ct-section { font-size:13px; font-weight:600; text-transform:uppercase; letter-spacing:.06em; color:var(--text-muted); margin:28px 0 12px; }
		.ct-eyebrow { font-size:13px; color:var(--text-muted); }
		.ct-head { display:flex; justify-content:space-between; align-items:center; gap:16px; margin:4px 0 20px; flex-wrap:wrap; }
		.ct-head-right { display:flex; align-items:center; gap:14px; }
		.ct-pill { font-size:12px; font-weight:500; padding:4px 10px; border-radius:999px; background:color-mix(in srgb,#f59e0b 15%,transparent); color:#b45309; }
		.ct-health { display:flex; align-items:center; gap:10px; position:relative; background:var(--card-bg); border:1px solid var(--border-color); border-radius:14px; padding:8px 16px 8px 8px; }
		.ct-health svg { width:52px; height:52px; } .ct-health > b { position:absolute; left:8px; width:52px; text-align:center; font-size:16px; }
		.ct-health span { display:block; font-size:12px; color:var(--text-muted); } .ct-health strong { font-size:15px; color:#16a34a; }
		.ct-ring-bg { fill:none; stroke:var(--border-color); stroke-width:5; } .ct-ring { fill:none; stroke:#16a34a; stroke-width:5; stroke-linecap:round; }
		.ct-card { background:var(--card-bg); border:1px solid var(--border-color); border-radius:16px; padding:18px; box-shadow:0 1px 2px rgba(16,24,40,.04); min-width:0; }
		.ct-card > header { display:flex; align-items:center; gap:10px; margin-bottom:14px; }
		.ct-click { cursor:pointer; transition:background .15s, box-shadow .15s, transform .15s; }
		.ct-card.ct-click:hover { box-shadow:0 6px 18px rgba(16,24,40,.08); transform:translateY(-1px); }
		.ct-ico { width:30px; height:30px; border-radius:9px; display:inline-flex; align-items:center; justify-content:center; flex:none; }
		.ct-ico svg { width:17px; height:17px; }
		${Object.entries({ blue: "#3b82f6", green: "#16a34a", amber: "#d97706", red: "#dc2626", violet: "#7c3aed", teal: "#0d9488", indigo: "#4f46e5" })
			.map(([k, c]) => `.ct-tone-${k} { color:${c}; background:color-mix(in srgb, ${c} 13%, transparent); }`).join("\n")}
		.ct-big { font-size:28px; font-weight:650; letter-spacing:-.02em; color:var(--heading-color, var(--text-color)); line-height:1.15; }
		.ct-note { font-size:13px; color:var(--text-muted); margin-top:4px; }
		.ct-hint { font-size:12px; color:var(--text-muted); text-align:right; }
		.ct-warn { color:#d97706; } .ct-bad-text { color:#dc2626 !important; } .ct-good-text { color:#16a34a !important; }
		.ct-kpis { display:grid; grid-template-columns:repeat(6, minmax(0,1fr)); gap:var(--gap); margin-bottom:var(--gap); }
		.ct-kpi .ct-big { font-size:26px; }
		.ct-kpi-value { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
		.ct-kpi > header { margin-bottom:10px; } .ct-kpi h3 { font-size:13px; color:var(--text-muted); font-weight:500; }
		.ct-change { font-size:11.5px; font-weight:600; padding:2px 7px; border-radius:999px; white-space:nowrap; }
		.ct-good { color:#16a34a; background:color-mix(in srgb,#16a34a 12%,transparent); } .ct-bad { color:#dc2626; background:color-mix(in srgb,#dc2626 12%,transparent); }
		.ct-progress { height:6px; background:var(--control-bg); border-radius:99px; margin-top:8px; overflow:hidden; } .ct-progress span { display:block; height:100%; background:#3b82f6; border-radius:99px; }
		.ct-row { display:grid; gap:var(--gap); margin-bottom:var(--gap); }
		.ct-stackcol { display:flex; flex-direction:column; gap:var(--gap); min-width:0; } .ct-row-in { margin-bottom:0; flex:1; }
		.ct-row-in .ct-cols { height:150px; }
		.ct-row-3 { grid-template-columns:repeat(3, minmax(0,1fr)); } .ct-row-21 { grid-template-columns:minmax(0,2fr) minmax(0,1fr); }
		.ct-row-2 { grid-template-columns:repeat(2, minmax(0,1fr)); } .ct-row-cash { grid-template-columns:minmax(0,1.5fr) minmax(0,1fr) minmax(0,1fr); }
		.ct-trend-head { display:flex; gap:36px; flex-wrap:wrap; }
		.ct-trend-head span { display:block; font-size:12px; color:var(--text-muted); } .ct-trend-head b { font-size:20px; font-weight:650; color:var(--heading-color, var(--text-color)); }
		.ct-trend-head em { font-style:normal; font-size:12px; color:#3b82f6; margin-left:8px; font-weight:600; }
		.ct-svg { width:100%; height:auto; display:block; margin-top:12px; }
		.ct-svg-grid { stroke:var(--border-color); } .ct-svg-axis { font-size:11px; fill:var(--text-muted); }
		.ct-svg-hit { fill:transparent; } .ct-svg-month { cursor:pointer; } .ct-svg-month:hover .ct-svg-hit { fill:var(--control-bg); }
		.ct-svg-bar { fill:#3b82f6; } .ct-svg-month:hover .ct-svg-bar { fill:#2563eb; }
		.ct-svg-exp { fill:#f87171; } .ct-svg-month:hover .ct-svg-exp { fill:#ef4444; }
		.ct-svg-ly { fill:none; stroke:#94a3b8; stroke-width:2; stroke-dasharray:5 4; pointer-events:none; } .ct-svg-ly-dot { fill:#94a3b8; pointer-events:none; }
		.ct-hint-inline { margin-left:auto; }
		.ct-actions { list-style:none; margin:0; padding:0; }
		.ct-actions li { display:flex; gap:12px; align-items:center; padding:13px 10px; margin:0 -10px; border-radius:10px; font-size:14px; }
		.ct-actions li:hover { background:var(--control-bg); }
		.ct-actions li + li { border-top:1px solid var(--border-color); }
		.ct-actions span { flex:1; color:var(--text-color); font-weight:500; }
		.ct-actions .ct-dot { width:9px; height:9px; }
		.ct-act-chip { font-style:normal; font-size:12px; font-weight:600; padding:3px 10px; border-radius:999px; white-space:nowrap; }
		.ct-act-red { color:#b91c1c; background:color-mix(in srgb,#ef4444 13%,transparent); }
		.ct-act-amber { color:#b45309; background:color-mix(in srgb,#f59e0b 15%,transparent); }
		.ct-act-blue { color:#1d4ed8; background:color-mix(in srgb,#3b82f6 13%,transparent); }
		.ct-dot-blue { background:#3b82f6; }
		.ct-stacks { margin-top:14px; }
		.ct-stackrow { display:grid; grid-template-columns:120px 1fr 62px; gap:10px; align-items:center; padding:7px 6px; margin:0 -6px; border-radius:8px; }
		.ct-stackrow:hover, .ct-govt:hover, .ct-fx:hover, .ct-bullet:hover, .ct-tl-row:hover, .ct-gst-sum:hover { background:var(--control-bg); }
		.ct-stack-label b { display:block; font-size:12.5px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; } .ct-stack-label span { font-size:11px; color:var(--text-muted); }
		.ct-stack { display:flex; height:14px; border-radius:4px; overflow:hidden; gap:2px; } .ct-stack span { display:block; height:100%; }
		.ct-stack-total { font-size:12.5px; font-weight:600; text-align:right; }
		.ct-legend { display:flex; flex-wrap:wrap; gap:6px 14px; margin-top:12px; font-size:11.5px; color:var(--text-muted); }
		.ct-legend i { display:inline-block; width:9px; height:9px; border-radius:3px; margin-right:5px; vertical-align:-1px; }
		.ct-cash-sum { display:grid; grid-template-columns:1.4fr 1fr 1fr; gap:10px; }
		.ct-cash-sum > div { border-radius:12px; padding:10px 12px; background:var(--control-bg); }
		.ct-cash-sum span { display:block; font-size:12px; color:var(--text-muted); } .ct-cash-sum b { font-size:20px; font-weight:650; color:var(--heading-color, var(--text-color)); }
		.ct-cash-sum em { display:block; font-style:normal; font-size:12px; font-weight:600; margin-top:2px; }
		.ct-cash-in { background:color-mix(in srgb,#10b981 11%,transparent) !important; } .ct-cash-in b { color:#047857; }
		.ct-cash-out { background:color-mix(in srgb,#ef4444 9%,transparent) !important; } .ct-cash-out b { color:#b91c1c; }
		.ct-wf { display:flex; gap:4px; margin-top:22px; height:250px; position:relative; padding-left:34px; }
		.ct-wf-grids { position:absolute; left:34px; right:0; top:0; bottom:44px; pointer-events:none; }
		.ct-wf-grid { position:absolute; left:0; right:0; border-top:1px dashed var(--border-color); }
		.ct-wf-grid span { position:absolute; left:-34px; top:-8px; font-size:10.5px; color:var(--text-muted); }
		.ct-wf-link { position:absolute; left:88%; width:calc(24% + 4px); border-top:1.5px dotted #94a3b8; z-index:1; }
		.ct-wf-v-in { color:#047857; } .ct-wf-v-out { color:#b91c1c; }
		.ct-wf-col { flex:1; display:flex; flex-direction:column; min-width:0; border-radius:8px; position:relative; z-index:1; }
		.ct-wf-col:hover { background:var(--control-bg); }
		.ct-wf-track { position:relative; flex:1; border-bottom:1px solid var(--border-color); }
		.ct-wf-track span { position:absolute; left:12%; right:12%; border-radius:5px; box-shadow:inset 0 -2px 0 rgba(0,0,0,.08); }
		.ct-wf-track em { position:absolute; left:0; right:0; text-align:center; font-style:normal; font-size:10.5px; font-weight:600; transform:translateY(-3px); white-space:nowrap; }
		.ct-wf-start { background:#64748b; } .ct-wf-end { background:#3b82f6; } .ct-wf-in { background:#10b981; } .ct-wf-out { background:#f87171; }
		.ct-wf-label { font-size:11.5px; color:var(--text-muted); text-align:center; line-height:1.25; height:44px; padding-top:8px; }
		.ct-gst-sum { margin-top:14px; border:1px solid var(--border-color); border-radius:12px; padding:8px 12px; }
		.ct-gst-sum > div { display:flex; justify-content:space-between; font-size:13px; padding:4px 0; } .ct-gst-sum span { color:var(--text-muted); }
		.ct-gst-total { border-top:1px dashed var(--border-color); margin-top:4px; padding-top:8px !important; } .ct-gst-total b { font-size:16px; }
		.ct-chips { display:flex; flex-wrap:wrap; gap:6px; margin-top:12px; }
		.ct-chip { font-style:normal; font-size:12px; padding:3px 10px; border-radius:999px; background:var(--control-bg); color:var(--text-color); white-space:nowrap; }
		.ct-chip-warn { background:color-mix(in srgb,#f59e0b 16%,transparent); color:#b45309; } .ct-chip-good { background:color-mix(in srgb,#16a34a 13%,transparent); color:#15803d; font-weight:600; }
		.ct-cols { display:flex; gap:12px; height:190px; margin-top:16px; }
		.ct-col { flex:1; display:flex; flex-direction:column; align-items:center; border-radius:8px; padding:4px 2px 0; }
		.ct-col:hover { background:var(--control-bg); }
		.ct-col em { font-style:normal; font-size:12px; font-weight:600; }
		.ct-col-track { flex:1; width:60%; display:flex; align-items:flex-end; border-bottom:1px solid var(--border-color); }
		.ct-col-track span { display:block; width:100%; border-radius:6px 6px 0 0; min-height:2px; }
		.ct-col-label { font-size:11px; color:var(--text-muted); text-align:center; padding:6px 0; height:36px; }
		.ct-govt, .ct-fx, .ct-bullet { padding:8px; margin:6px -8px 0; border-radius:10px; }
		.ct-govt-top, .ct-fx-top, .ct-bullet-top { display:flex; justify-content:space-between; font-size:13px; } .ct-govt-top span, .ct-fx-top span { color:var(--text-muted); }
		.ct-split-bar { height:8px; border-radius:99px; background:color-mix(in srgb,#f59e0b 25%,transparent); margin:7px 0 5px; overflow:hidden; }
		.ct-split-bar span { display:block; height:100%; background:#10b981; border-radius:99px; }
		.ct-govt-sub { font-size:12px; color:var(--text-muted); display:flex; align-items:center; gap:6px; } .ct-govt-sub em { margin-left:auto; font-style:normal; white-space:nowrap; }
		.ct-dot { width:7px; height:7px; border-radius:50%; flex:none; } .ct-dot-red { background:#ef4444; } .ct-dot-amber { background:#f59e0b; } .ct-dot-green { background:#10b981; }
		.ct-fx-bar { display:flex; height:22px; border-radius:6px; overflow:hidden; margin-top:6px; font-size:11px; font-weight:600; }
		.ct-fx-bar span { background:#10b981; color:#fff; display:flex; align-items:center; padding-left:8px; }
		.ct-fx-bar i { flex:1; font-style:normal; background:var(--control-bg); color:var(--text-muted); display:flex; align-items:center; justify-content:flex-end; padding-right:8px; }
		.ct-rate { display:grid; grid-template-columns:auto auto auto auto 1fr; gap:4px 10px; align-items:baseline; margin-top:14px; font-size:12.5px; border-top:1px solid var(--border-color); padding-top:12px; }
		.ct-rate span { color:var(--text-muted); } .ct-rate em { font-style:normal; font-weight:600; text-align:right; }
		.ct-tl-axis, .ct-tl-row { display:grid; grid-template-columns:170px 1fr 64px; gap:12px; align-items:center; }
		.ct-tl-months { position:relative; height:36px; font-size:11.5px; color:var(--text-muted); }
		.ct-tl-months span { position:absolute; transform:translateX(-50%); } .ct-tl-months b { position:absolute; top:18px; transform:translateX(-50%); color:#fff; background:#ef4444; font-size:10.5px; padding:1px 7px; border-radius:999px; }
		.ct-tl-body { position:relative; }
		.ct-tl-today { position:absolute; top:0; bottom:0; left:calc(170px + 12px + (100% - 170px - 64px - 24px) * var(--x) / 100); border-left:1.5px dashed #ef4444; z-index:1; pointer-events:none; }
		.ct-tl-row { padding:7px 6px; margin:0 -6px; border-radius:8px; }
		.ct-tl-label b { display:block; font-size:13px; } .ct-tl-label span { font-size:11.5px; color:var(--text-muted); }
		.ct-tl-track { position:relative; height:26px; background:var(--control-bg); border-radius:6px; }
		.ct-tl-track > i { position:absolute; top:0; bottom:0; border-left:1px solid var(--card-bg); }
		.ct-tl-track span { position:absolute; top:2px; bottom:2px; border-radius:6px; color:#fff; font-size:11px; font-weight:600; display:flex; align-items:center; padding:0 8px; white-space:nowrap; overflow:hidden; }
		.ct-tl-value { font-size:12.5px; font-weight:600; text-align:right; }
		.ct-fn { display:flex; flex-direction:column; align-items:center; gap:2px; margin-top:6px; }
		.ct-fn-step { width:100%; display:flex; flex-direction:column; align-items:center; border-radius:10px; padding:4px 0; }
		.ct-fn-step:hover { background:var(--control-bg); }
		.ct-fn-bar { color:#fff; font-size:13px; text-align:center; padding:10px 8px; border-radius:10px; } .ct-fn-bar b { font-size:16px; margin-right:4px; }
		.ct-fn-value { font-size:12px; color:var(--text-muted); margin-top:3px; }
		.ct-fn-rate { font-size:11.5px; color:var(--text-muted); } .ct-fn-rate::before { content:"↓ "; }
		.ct-bullet-track { position:relative; height:12px; background:var(--control-bg); border-radius:4px; margin:7px 0 5px; }
		.ct-bullet-zone { position:absolute; left:0; top:0; bottom:0; background:color-mix(in srgb,#ef4444 14%,transparent); border-radius:4px 0 0 4px; }
		.ct-bullet-track span { position:absolute; left:0; top:3px; height:6px; background:#7c3aed; border-radius:3px; } .ct-bullet-track span.ct-bullet-low { background:#ef4444; }
		.ct-bullet-track em { position:absolute; top:-3px; bottom:-3px; width:2.5px; background:var(--heading-color, #111); border-radius:2px; }
		.ct-bullet-sub { font-size:12px; color:var(--text-muted); }
		.ct-table { width:100%; border-collapse:collapse; margin-top:14px; font-size:12.5px; }
		.ct-table th { text-align:left; font-weight:500; font-size:11.5px; color:var(--text-muted); padding:6px; border-bottom:1px solid var(--border-color); }
		.ct-table td { padding:8px 6px; border-bottom:1px solid var(--border-color); vertical-align:middle; }
		.ct-table tr:last-child td { border-bottom:0; } .ct-table tbody tr:hover { background:var(--control-bg); }
		.ct-table td b { display:block; font-weight:600; } .ct-table td span { font-size:11.5px; color:var(--text-muted); }
		.ct-mini-bar { height:6px; background:var(--control-bg); border-radius:99px; overflow:hidden; width:80px; margin-bottom:3px; } .ct-mini-bar span { display:block; height:100%; background:#4f46e5; }
		.ct-claim { margin-top:12px; font-size:12.5px; padding:8px 10px; border-radius:10px; background:color-mix(in srgb,#f59e0b 11%,transparent); }
		.ct-dtable { width:100%; border-collapse:collapse; font-size:13px; } .ct-dtable th { text-align:left; color:var(--text-muted); font-weight:500; border-bottom:1px solid var(--border-color); padding:8px; }
		.ct-dtable td { padding:8px; border-bottom:1px solid var(--border-color); } .ct-dnote { font-size:13px; } .ct-dmuted { color:var(--text-muted); font-size:12px; margin-top:10px; }
		.ct-donut-wrap { display:flex; align-items:center; gap:20px; margin-top:14px; }
		.ct-donut { width:180px; height:180px; flex:none; }
		.ct-donut-arc { transition:stroke-width .15s; } .ct-donut-arc:hover { stroke-width:22; }
		.ct-donut-v { font-size:11px; font-weight:700; fill:var(--heading-color, var(--text-color)); }
		.ct-donut-l { font-size:7.5px; fill:var(--text-muted); }
		.ct-donut-legend { flex:1; min-width:0; }
		.ct-dl { display:flex; align-items:center; gap:10px; padding:8px; margin:0 -8px; border-radius:10px; }
		.ct-dl:hover { background:var(--control-bg); }
		.ct-dl > i { width:11px; height:11px; border-radius:3px; flex:none; }
		.ct-dl-name { flex:1; min-width:0; } .ct-dl-name b { display:block; font-size:13.5px; } .ct-dl-name span { font-size:12px; color:var(--text-muted); }
		.ct-dl-share { text-align:right; } .ct-dl-share b { display:block; font-size:14px; } .ct-dl-share span { font-size:11.5px; font-weight:600; }
		.ct-sub { font-size:12px; font-weight:600; color:var(--text-muted); margin:16px 0 6px; }
		.ct-igst { display:flex; gap:10px; height:130px; align-items:flex-end; }
		.ct-igst-col { flex:1; height:100%; display:flex; flex-direction:column; justify-content:flex-end; align-items:center; border-radius:8px; padding-top:2px; }
		.ct-igst-col:hover { background:var(--control-bg); }
		.ct-igst-col em { font-style:normal; font-size:11px; color:var(--text-muted); }
		.ct-igst-col span { width:60%; background:color-mix(in srgb,#14b8a6 45%,transparent); border-radius:5px 5px 0 0; margin-top:3px; }
		.ct-igst-col span.ct-igst-now { background:#0d9488; } .ct-igst-col b { font-size:11px; font-weight:500; color:var(--text-muted); padding:4px 0; }
		.ct-mks { margin-top:10px; }
		.ct-mk { display:flex; gap:12px; align-items:center; padding:9px 8px; margin:0 -8px; border-radius:10px; }
		.ct-mk:hover { background:var(--control-bg); }
		.ct-mk-rank { width:26px; height:26px; border-radius:50%; background:var(--control-bg); display:flex; align-items:center; justify-content:center; font-size:12px; font-weight:600; color:var(--text-muted); flex:none; }
		.ct-mk-body { flex:1; min-width:0; }
		.ct-mk-top { display:flex; justify-content:space-between; font-size:13.5px; } .ct-mk-top span { font-weight:600; }
		.ct-mk-bar { height:8px; background:var(--control-bg); border-radius:99px; overflow:hidden; margin:6px 0 4px; } .ct-mk-bar span { display:block; height:100%; border-radius:99px; }
		.ct-mk-sub { display:flex; justify-content:space-between; font-size:12px; color:var(--text-muted); } .ct-mk-sub em { font-style:normal; font-weight:600; }
		@media (max-width:1280px) { .ct-kpis { grid-template-columns:repeat(3, minmax(0,1fr)); } .ct-row-3 { grid-template-columns:repeat(2, minmax(0,1fr)); } .ct-row-21, .ct-row-cash { grid-template-columns:1fr; } }
		@media (max-width:760px) { .ct { padding:8px 12px 32px; } .ct-kpis, .ct-row-3, .ct-row-2, .ct-cash-sum { grid-template-columns:1fr; } .ct-tl-axis, .ct-tl-row { grid-template-columns:110px 1fr 54px; } .ct-tl-today { display:none; } }
		</style>`;
	}
};
