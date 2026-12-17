# TrusFarm sales demo plan

Site: `trusfarm.local` (company **TrusFarm**) on the `flitz_interactive` bench.
Stack: Frappe 16.66, ERPNext 16.63, India Compliance 16.12, Exim 16.0 (Finbyz), and this app (`trusfarm_demo`).

## Business

TrusFarm (Halvad, Gujarat) is a merchant exporter of Indian spices, oilseeds, peanuts and guar gum, in bulk.

- It buys cleaned, sorted goods from suppliers and manufactures nothing.
- For each inquiry it asks several suppliers for rates, picks the cheapest and quotes the buyer in USD.
- Customs (CHA) and freight forwarding are outsourced.
- Its main problems are export documents and knowing the status of payments and deliveries.
- The demo must run from **Lead to BRC closed**.

## Rules for all steps

- Work only on `trusfarm.local`. Never touch another site.
- Put all custom work in `trusfarm_demo`. Never edit frappe, erpnext, india_compliance or exim files.
- Keep custom fields, reports, print formats, workspaces and settings as files in the app, so a fresh install recreates them.
- Read the real DocType JSON and code before using a field name. Do not guess.
- Create records through normal Frappe documents (insert, submit and the app's own mapping functions). Never write stock, ledger or status values with SQL or `db_set` to make a number look right.
- Every setup script must be safe to run twice without making duplicates.
- TrusFarm is a real company. Never use its real GSTIN, IEC, bank details, staff or customer names. All buyers, suppliers, GSTINs, prices and orders are fictional. Emails use `example.com`.
- Keep e-invoice, e-waybill and all GST API calls off.
- If a result differs from the expected number, find the cause and report it. Never change the expected number or skip the check.
- Do not commit or push anything unless asked.
- At the end of each step: run the checks, update this checklist, and show a short pass/fail table and what to open in the browser.

## Progress

- [x] Groundwork: versions checked, full backup taken, `mute_emails` and `developer_mode` set on the site, `trusfarm_demo` created and installed, this plan saved (2026-12-17)
- [x] 1. Setup: company address, sample GSTIN/PAN/IEC, exim accounts, USD receivable and bank, GST settings, LUT, USD = 90 INR, batches on (2026-12-17)
- [x] 2. Masters: 6 customers, 13 suppliers, 19 stock items + 6 service items, 7 QC templates, ports, payment terms, containers, 0.1% tax (2026-12-17). Run `bench --site trusfarm.local execute trusfarm_demo.setup.masters.run`, check with `...masters.check` (31 checks)
- [x] 3. Document tracker on Export Shipment (2026-12-17). Template: `bench --site trusfarm.local execute trusfarm_demo.setup.documents.run`. Checks: `...execute trusfarm_demo.tests.document_tracker_checks.run` (43 checks, temporary shipments deleted afterwards)
- [x] 4. Costing and prints (2026-12-17). Export Costing doctype, Opportunity button, 4 print formats (`setup/print_formats.py`). Checks: `bench --site trusfarm.local execute trusfarm_demo.tests.step4_checks.run` (53 checks; add `--kwargs "{'pdf_dir': '/some/folder'}"` to write PDFs)
- [x] 5. One full order: TF-01 from Lead to BRC closed (2026-12-17). `bench --site trusfarm.local execute trusfarm_demo.demo.tf01.run`, checks `...demo.tf01_checks.run` (45 checks + General Ledger). Both open decisions settled in step 6
- [x] 6. Mock data (2026-12-17): TF-01 to TF-14 and 5 leads. `bench --site trusfarm.local demo-data create | check | reset` (39 checks, all pass since step 7). Backup in `sites/trusfarm.local/private/demo-backups/before-mock-data/`
- [x] 7. Status reports (2026-12-17): Order Status, GST 90-Day Tracker, Documents Due; TrusFarm Demo Settings; daily in-app alerts. Rules in `trusfarm_demo/export_rules.py`. Checks: `bench --site trusfarm.local execute trusfarm_demo.tests.step7_checks.run` (82 checks)
- [ ] 8. Dashboards
- [ ] 9. Rehearsal

## Reference

**Backup taken before any demo work** (2026-12-17 19:24, with files), in `sites/trusfarm.local/private/backups/`:

- `20261217_192403-trusfarm_local-database.sql.gz`
- `20261217_192403-trusfarm_local-files.tar`
- `20261217_192403-trusfarm_local-private-files.tar`
- `20261217_192403-trusfarm_local-site_config_backup.json`

Restore (from the bench folder):

```
bench --site trusfarm.local restore \
  sites/trusfarm.local/private/backups/20261217_192403-trusfarm_local-database.sql.gz \
  --with-public-files sites/trusfarm.local/private/backups/20261217_192403-trusfarm_local-files.tar \
  --with-private-files sites/trusfarm.local/private/backups/20261217_192403-trusfarm_local-private-files.tar
bench --site trusfarm.local migrate
```

`bench restore` asks for the MariaDB root password, and none is configured in this bench. Without it, the database alone can be loaded through the local socket login: `gzcat <database.sql.gz> | mariadb _42b7249d9c44379c`, then `bench --site trusfarm.local migrate`.

**Uncommitted changes in `apps/exim`** (made before this plan; keep, do not change or commit):

- `exim/hooks.py`: `required_apps` and the `add_to_apps_screen` home tile
- `exim/exim/doctype/export_shipment/export_shipment.json`: removed the broken `fetch_from: sales_order.notify_party`, which blocked saving any Export Shipment linked to a Sales Order
- untracked: `exim/exim/workspace/` (Exim workspace), `exim/exim/page/control_tower/` (Control Tower dashboard, static demo data), `exim/desktop_icon/`, `exim/public/images/exim-logo.svg`

## Sample identities used (fictional)

| What | Value |
|---|---|
| Company GSTIN | 24AAACD0001A1Z0 (valid check digit) |
| Company PAN and IEC | AAACD0001A |
| Bank | Demo Bank, EEFC USD, account 000000000001, IFSC DEMO0000001, SWIFT DEMOINBBXXX |
| LUT | AD2404260000001, valid 2026-04-01 to 2027-03-31 |
| Supplier PANs | AABFD1001K to AABCD2007K, GSTINs built from them for Gujarat (24) |

## Step 2 notes

- All 6 HSN codes exist in India Compliance's list. All still need a CHA's confirmation; blanched peanuts (12024210) and hulled sesame (12074090) may need a different code.
- Service SAC codes, also to confirm: Transport 996791, CHA 996712, Sea Freight 996521, Marine Insurance 997136, Lab Testing 998346, Fumigation 998531.
- Grade is the custom field `Item.variety` (label Grade). Exim's make_export_shipment already copies `Item.variety` to Export Shipment Item; a property setter also fetches it on rows added by hand.
- QC limits: ERPNext checks min <= reading <= max, so "min only" limits use 100 as the ceiling and "max only" limits use 0 as the floor. Guar Gum has two templates (99.50 and 99.90), so there are 7 templates in 6 product groups.
- Payment terms use "Day(s) after invoice date". Payment Term offers "Day(s) after bl date", but Payment Terms Template Detail does not, so a template cannot use it.
- Stock Settings "Activate Serial / Batch No for Item" was switched on; v16 refuses batch items without it.
- Currency Exchange Settings: ERPNext tests the live rate provider on every save, even when switching it off. The script tries a normal save and, only if the provider is unreachable, sets the switch directly and clears cached rates.
- The 0.1% template carries input accounts only (IGST 0.1%, CGST 0.05%, SGST 0.05%); India Compliance accepted it.

## Step 3 notes (document tracker)

- Verified in code: exim never fills `required_documents` on Export Shipment and never updates `Required Document.status` there (only Import Shipment's form script and the attachment-PDF utility read the table). The Document Template Mapping comment says another app (`constro_chem`, not installed) did the copying.
- Code: `document_tracker.py` (validate hook on Export Shipment + daily job `refresh_late_documents`), `public/js/export_shipment.js` (summary line, Mark Received / Checked / Sent to Buyer), fields in `setup/customizations.py`, template rules in `setup/documents.py`.
- Rules live on Document Template Item rows: Responsible Party, Due Based On (Order Date / Loading Date / ETD / After Payment), Due Offset (Days), Only for Incoterms, Only for Item Groups, Not for Item Groups. "Not for Item Groups" skips a row only when every item is in those groups.
- Order Date = the Sales Order date; without one, the Proforma Invoice Date; without that, the shipment's creation date.
- A row counts as changed by a user if it is not Pending, has a file, a note, a person or dates, or its party, mandatory flag or due date differ from what the template set (kept in hidden `auto_*` fields). Changed and user-added rows are never removed or overwritten.
- Template filling runs on create and on template change, not when the incoterm or items change later.
- Received = Final Received or Sent to Buyer; Draft BL also when Checked. Only mandatory rows count. "Sent to Buyer" status = all mandatory rows sent, Draft BL excepted.
- exim sets the shipment status to Loading as soon as `loading_date` is filled, so a planned loading date entered early also moves the status.
- The tracker fields sit on the shared Required Document table, so they also appear on Import Shipment's table; exim's old status column is hidden from the grid for both.
- New Export Shipments default to the "Agri Export Set" template (property setter on `document_template`).

## Step 4 notes (costing and prints)

- Export Costing (`trusfarm_demo/doctype/export_costing`): one `calculate()` used by the form (live), the save and the tests. Total cost = goods + transport + CHA/port + freight and insurance converted at the exchange rate. Margin % is on sales. FOB = sales minus freight and insurance. Expected RoDTEP = FOB x RoDTEP %. Expected profit = margin + RoDTEP. Target Margin % suggests price = total cost / (1 - target) / rate / qty.
- The plan's test case matches exactly (goods 28,84,000; total cost 30,09,400; sales 37,100 USD = 33,39,000; margin 3,29,600 = 9.87%; FOB 32,79,600; RoDTEP 32,796; profit 3,62,396).
- Opportunity button "Create Export Costing": pick the item and a submitted Supplier Quotation that quotes it. Brings in the supplier's rate per MT and the "Transport to Port" line of that quote.
- Export Costing button "Create Quotation": ERPNext's own Opportunity -> Quotation mapping, narrowed to the costed item, in USD at the costing's rate and price. Only a hidden, never-printed link back to the costing goes on the Quotation; checks confirm no supplier rate, cost or margin is in the Quotation data or any print.
- Export Costing is visible to System Manager, Sales Manager and Accounts Manager only (supplier rates).
- The costing's currency field is `selling_currency`: a field named `currency` is filled from the global default (INR) on new records.
- Quotation got export fields with exim's Sales Order fieldnames (ports, countries, pre-carriage, marks, partial/trans-shipment) plus final destination, shipment period and packing, which were also added to Sales Order so they carry over.
- Print formats: Export Proforma Invoice (Quotation), Export Proforma Invoice - Sales Order, Export Commercial Invoice and Export Packing List (Sales Invoice). One shared style in `templates/print/export_macros.html`, data from `print_utils.export_print_context`. Logo: the file the user gave (trusfarm.com URL), copied unchanged to `public/images/trusfarm-logo.png`, embedded in the page. PDF engine: Chrome (set on each format; wkhtmltopdf is not installed).
- Fixed in step 2's data: the "30% Advance, 70% Against BL" template had both lines due on the invoice date, which ERPNext rejects; the 70% line is now 7 days after the invoice date (sample).
- exim's Sales Invoice "Pre-carriage By" has no blank option, so it defaults to "BY TRAIN" and prints that unless changed.
- A Sales Order SAL-ORD-2026-00001 (customer Mohibat Impex, item Custom Duty) exists from before this plan; left untouched.
- Purchase print formats (added on request after step 4): TrusFarm Request for Quotation, TrusFarm Purchase Order, TrusFarm Goods Receipt Note (Purchase Receipt), TrusFarm Purchase Invoice. Same shared style; data from `print_utils.purchase_print_context`. Checks: `bench --site trusfarm.local execute trusfarm_demo.tests.purchase_print_checks.run` (27 checks with PDFs). Hand-worked GST: 14 MT x 2,06,000 = 28,84,000; 0.1% = CGST 1,442 + SGST 1,442; total 28,86,884.
- RFQ prints are one copy per supplier (ERPNext's design): the first supplier unless one is picked in the print or PDF dialog.
- The purchase tax template's rows show a header rate of 9%, but the item's 0.1% template sets the real rate per line; prints show the line rate (0.1%) and the tax amounts, never the 9%.
- Items do not have "Inspection Required before Purchase" on, so ERPNext refuses a Quality Inspection against a receipt and the GRN shows QC "Pending". Decide whether to switch it on (it then blocks receipts until a QI is submitted).

## Step 5 notes (BRC fix, Demo Ref, order TF-01)

- BRC fix (`brc_fix.py`): exim's `get_payment_entry_amount` (exim/exim/doctype/brc_management/brc_management.py, ~line 79) sums every payment on the invoice and the form sends no Payment Entry, so each BRC row got the full invoice. A `before_validate` / `before_update_after_submit` hook sets each row to its own Payment Entry's allocation; the form script corrects the value after exim's lookup. Test: `...tests.brc_checks.run` (8 checks).
- Demo Ref: read-only `demo_ref` on 24 transaction doctypes. `demo_ref.tag` (doc_events "*" before_insert) fills it while a demo script sets `frappe.flags.demo_ref`, including records exim creates itself. `demo_ref.records("TF-01")` lists them (24 records).
- Exim bugs met in TF-01, fixed from trusfarm_demo:
  - exim/exim/doc_events/import_shipment_links.py:60 reads Purchase Receipt.import_shipment, which exim never creates: every Quality Inspection against a Purchase Receipt failed. Added the field (EXIM_MISSING_FIELDS).
  - exim/exim/doctype/export_shipment/export_shipment.json:286 fetches vessel_name from sales_order.vessel_no, which does not exist: every shipment linked to an order failed on save. Cleared by property setter.
- Backdating limits (ERPNext compares validity with today, not the document date): a backdated Quotation with a past "Valid until" cannot become a Sales Order (quotation.py ~428), so TF-01's Quotation has no validity date; the Supplier Quotation -> Purchase Order mapper refuses an expired quote (supplier_quotation.py:275), so the PO is built directly with each line linked to the chosen quote.
- Lead -> customer: TF-01's buyer already existed, so the Lead is linked through Customer "From Lead"; the Lead is Converted.
- exim makes the Delivery Note and the Sales Invoice both from the Sales Order lines, so the invoice is not linked to the Delivery Note (the note stays "To Bill").
- Items now have "Inspection Required before Purchase" on (every lot tested); a Purchase Receipt needs a submitted Quality Inspection.
- RoDTEP claims are debited to "RoDTEP Scrip Ledger - TF" (e-scrip in the ICEGATE ledger), a sample account.
- DECIDED in step 6 (take rate from Item, rebuild TF-01): exim's fixture gives Sales Invoice Item.duty_drawback_rate a default of 1.5 (exim/fixtures/custom_field.json) and does not fetch it from the Item, so every export invoice books 1.5% drawback. TF-01 has a Duty Drawback Entry of 49,194 (1.5% of FOB 32,79,600) that the plan did not expect. Suggested fix: property setters clearing that default and fetching the rate from Item.duty_drawback_rate; then rebuild TF-01's invoice chain if wanted.
- DECIDED in step 6 (hide on Quotation): with stock on hand, ERPNext stores the item's valuation rate (2,06,000) and gross profit on Quotation Item rows. Not printed, but visible on the form, against the step 4 rule. step4_checks reports it (1 failure). Suggested fix: hide those two fields on Quotation Item, or clear them for export quotations.

## Step 6 notes (mock data)

- Backup "before mock data": `sites/trusfarm.local/private/demo-backups/before-mock-data/` (database, files, private files, config; taken 2026-12-17 22:28, before any step 6 change).
- Commands (`trusfarm_demo/commands.py`): `bench --site trusfarm.local demo-data create` (safe to run twice: a second run created nothing), `... demo-data check` (reads the database), `... demo-data reset` (lists counts per Demo Ref and per document type, asks y/N; only records with a Demo Ref are cancelled and deleted, masters stay). Code: `demo/mock_data.py`, `demo/mock_checks.py`, `demo/sample_pdf.py`.
- Drawback decision: property setters make Sales Invoice Item.duty_drawback_rate default blank and fetch from the Item. TF-01's invoice chain was rebuilt with `demo.tf01.rebuild_invoice_chain`; the 49,194 Duty Drawback Entry is gone. Drawback booked in the ledger: 0.
- Quotation decision: Valuation Rate and Gross Profit hidden on Quotation Item (property setters). step4_checks now 50/50.
- Step 3's three sample shipments (ES-0001 to ES-0003, no Demo Ref) were deleted by `create` so the demo has exactly 8 shipments.
- Names: Merlion -> Lionbay, Gulf -> Dunecrest, Saigon -> Mekora, Rotterdam -> Havenkruid, Istanbul -> Bosforia, New Jersey -> Garden Harbor (renamed in step 2, no "Demo" in names).
- Balance due dates: "70% Against BL" makes the balance due 7 days after the invoice, and ERPNext refuses a later due date while the template is linked (erpnext/accounts/party.py validate_due_date_with_template). For TF-03 to TF-06 and TF-08 the invoice keeps both schedule lines but has no template link, and the 70% line carries the plan's due date.
- TF-07 "loads in 5 days": exim sets status Loading as soon as Loading Date has a value (export_shipment.py STATUS_BY_DATE, set_status). To stay in Planning, TF-07 has ETD +8 / ETA +18 and "Planned loading" in Remarks, no Loading Date. Its net value shows -1,31,000 (charges only, no sale yet).
- TF-04 late documents: Final BL and Certificate of Origin have hand-set due dates -5 and -3 (the tracker keeps hand-set dates). All other mandatory documents received.
- DEMO SAMPLE PDFs (7): TF-08 Proforma, Lab Test Report, Commercial Invoice, Packing List; TF-02 Phytosanitary, Fumigation, Certificate of Origin. Text only, no logos, seals or signatures.
- RESOLVED in step 7 (SAL-ORD-2026-00001 cancelled on request): "Open orders" found 10 / USD 259,409, not 9 / 258,320. The extra one is SAL-ORD-2026-00001 (Mohibat Impex, USD 1,089, submitted, To Deliver and Bill), which was in the database before the demo (see Open points). 258,320 + 1,089 = 259,409. Every TF order matches.
- `reset` ran for real in step 7 (`--yes`): 0 Demo Ref records left; `create` rebuilt everything with the same numbers.

## Step 7 notes (status reports)

- Shared rules: `trusfarm_demo/export_rules.py` (`order_rows`, `gst_rows`, `document_rows`, `alerts`). Reports only filter and format; dashboards (step 8) should call the same functions.
- Settings: single DocType TrusFarm Demo Settings: GST Export Days 90, GST Warning Days 15, GST 0.1% Item Tax Template, Export Payment Months 9, RoDTEP Valid Until 2026-12-31, Alert Role System Manager. Stored on migrate (`setup.customizations.settings_defaults`, never overwrites).
- Purchase to order link: Purchase Order Item.sales_order / sales_order_item (ERPNext's own link, also copied to Purchase Receipt Item). It cannot be set after submit, so tf01.py and mock_data.py now set it at creation, and the demo was rebuilt with `demo-data reset --yes` then `create` (decision 2026-12-17).
- reset now switches on Accounts Settings "Delete linked ledger entries" for its run only (ERPNext's own on_trash removal, erpnext/controllers/accounts_controller.py:617) and restores it. The first reset (without it) had left 334 cancelled GL / stock / payment ledger rows of deleted documents; `mock_data.remove_orphan_ledger_rows` removed them (cancelled rows of missing vouchers only).
- SAL-ORD-2026-00001 (Mohibat Impex, USD 1,089) cancelled through the normal cancel, on request.
- Money rules: BRC Closed when every invoice's BRC is Completed; Paid when nothing outstanding; Overdue when a balance is past its due date or past shipment + Export Payment Months, or an unpaid advance is past its schedule date; Balance Due / Advance Received / Advance Due otherwise.
- Goods red when ETD passed and not shipped, ETA passed and not arrived, or the PO's expected date passed with no receipt. Documents red when any mandatory document is late.
- GST row: lines with the 0.1% item tax template; date = supplier bill date (else posting date); shipping bill date from the Export Shipment (else the Sales Invoice).
- Alerts: daily job `export_rules.alerts`, Notification Log type "Alert" (frappe never emails this type), once per user, document and subject per day. Today: 5 alerts each to Administrator and ankit@flitzinteractive.com (both System Manager).

## Lead form and lead data (2026-12-17, on request, before step 8)

- Lead form: 25 fields hidden with property setters (`LEAD_PROPERTY_SETTERS` in `setup/customizations.py`), none mandatory. The Analytics section, hidden by a system-generated setter from site setup, is shown again as "Lead Source" with only Source. Labels: Company, Company Name, Location.
- Lead data: `demo/leads.py`, run by `demo-data create` (Demo Ref TF-PIPE). Fills empty fields on the 6 existing demo leads, adds 10 leads (Germany, UK, Saudi Arabia, Malaysia, Japan, Kenya, Bangladesh, Morocco, Australia, Poland; statuses Lead, Open, Replied, Interested, Do Not Contact), a note on every lead, 6 follow-up ToDos and 3 Events. All fictional: example.com emails, .example websites, 555 phone numbers.
- ToDo and Event added to the Demo Ref doctypes. `reset` also removes the Contacts ERPNext creates for demo leads (CRM Settings: auto creation of contact) when they link only to demo leads.
- Follow-ups and events are assigned to Administrator; move them to the demo users in step 9.

## Party names

On 2026-12-17 the customers and suppliers were renamed from "Demo ..." to realistic fictional names (`setup/rename_parties.py`, via `frappe.rename_doc`, so all links followed; addresses and contacts renamed too). `setup/masters.py` now uses the new names.

| Customers | Goods suppliers | Service suppliers |
|---|---|---|
| Lionbay Spice Trading Pte Ltd (Singapore) | Kesarvan Agri Traders (Unjha) | Kutchway Customs Brokers (CHA, Mundra) |
| Dunecrest Foodstuff Trading LLC (Dubai) | Saurvali Agri Commodities (Rajkot) | Anchorvia Freight Forwarders (Gandhidham) |
| Mekora Nut Processing Co Ltd (Vietnam) | Gondalika Agro Traders (Gondal) | Bluewake Ocean Lines (Gandhidham) |
| Havenkruid Spice Import BV (Netherlands) | Tilvara Oilseeds (Rajkot) | Halvadi Roadways (Halvad) |
| Bosforia Food Import AS (Türkiye) | Girnarva Peanut Mills (Junagadh) | Navrakshak Marine Insurance (Ahmedabad) |
| Garden Harbor Foods Inc (USA) | Banasvi Guar Industries (Deesa) | Analytika Testing Labs (Ahmedabad) |
| | | Pestora Fumigation Services (Gandhidham) |

A quick web search found no company using 12 of these names; it is not a registry check.

## Open points

- "Demo" is still in: the bank name ("Demo Bank", bank account "EEFC USD - Demo Bank", branch address "Demo Bank, Halvad Branch (sample)") and the container remarks. All addresses are clean: each supplier has its own fictional street address in its town (`SUPPLIER_ADDRESS` in `setup/masters.py`), and TrusFarm's sample address is "Plot 12, GIDC Estate, Halvad-Morbi Highway, Halvad 363330".

- Records already on the site that look real, not fictional: Customer "Mohibat Impex", Supplier "Bhavesh bhai", Contact "Ankit Dalsaniya" (a real email address). Left untouched; decide whether to delete them.
- The Control Tower dashboard and the Exim workspace live in `apps/exim`, which the rules now say not to edit. Decide whether to move them into `trusfarm_demo`.
- The Control Tower shows static `DEMO_DATA`. Do not replace it with live data without explicit permission.
- `trusfarm_demo` was created with `--no-git`, so it has no git repository yet.

## Live Control Tower and presenter guide (17 Dec 2026)

- New page `trusfarm-control-tower` (trusfarm_demo/trusfarm_export/page/trusfarm_control_tower), data from `trusfarm_demo/control_tower.py`. Same layout as the exim page; every figure is read from submitted documents and the GL, using `export_rules` for actions and the score. The exim static page `/app/control-tower` is unchanged.
- The IGST card is replaced by a GST card: exports under LUT carry no IGST; supplier GST at 0.1% is shown as input credit.
- `DEMO_PRESENTER_GUIDE.md`: glossary, worked 0.1% GST example (PINV-26-00008), LUT, BRC (TF-01), Control Tower talk track, client Q&A.
- Known gaps until the approved history orders are built: no sales before September, so "vs last year" shows —; supplier invoices of the live orders are all unpaid (₹1.72 Cr), so the 30-day cash plan ends below zero.

## No "demo" word on screen (17 Dec 2026)

- App title and module: "TrusFarm Export" (module folder `trusfarm_demo/trusfarm_export`); settings DocType renamed to "TrusFarm Export Settings" (values kept).
- Bank "Kathiawar Trade Bank" (fictional), containers TRFU1000001–12, supplier address text refreshed, print footer "DEMO" removed, sample PDFs now "SAMPLE DOCUMENT" / `*-SAMPLE.pdf`.
- The Demo Ref field is hidden (label "Data Set"); the code still uses `demo_ref` to find and reset sample records.
- One-off script: `setup/remove_demo_word.py` (safe to run twice), then reset + create.
- Fixed: reset now runs Frappe's delayed comment cleanup itself (`settle_link_cleanup`); before, the late job deleted the new ES-0004's TF-01 guard comment.
- Checks after rebuild: demo-data 39, masters 32, document tracker 43, step4 50, purchase prints 23, BRC 8, TF-01 45, step7 82 — all pass.
- Still visible: the "Demo data" pill on exim's static `/app/control-tower` (exim file, not edited).
