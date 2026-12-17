# TrusFarm demo — presenter guide

For the person presenting. Plain words first, the screen to open second, the line to say third.
All buyers, suppliers, GSTINs and amounts in the demo are fictional.

---

## 1. The business in one minute

TrusFarm is a **merchant exporter**. It does not grow or process the goods. It:

1. gets an **enquiry** from a foreign buyer (cumin, fennel, peanuts…),
2. sends a **quotation** in USD,
3. on an **order**, buys the goods from an Indian supplier (trader or mill),
4. books a container, loads it, and ships it with the help of a **CHA** (customs agent) and a **forwarder**,
5. collects the money from the buyer (usually 30% advance, 70% when the bill of lading is sent),
6. proves to the bank that the money came in (**BRC**), and
7. claims export benefits from the government (**RoDTEP**).

The profit is: USD sale value × exchange rate − purchase cost − transport, CHA, freight and insurance + RoDTEP.

---

## 2. Words you will hear (glossary)

| Word | Plain meaning | Where in the demo |
|---|---|---|
| **FOB / CIF** | FOB: our price covers goods up to the ship in India. CIF: it also covers insurance and freight to the buyer's port. | Quotation, Sales Order (incoterm) |
| **LUT** (Letter of Undertaking) | A yearly form filed with GST. With it, we export **without charging IGST**. That is why the Taxes table on export quotes and invoices is empty, and the green banner says so. | Quotation, Sales Order, Sales Invoice, Payment Entry |
| **0.1% GST** | A special low GST rate when an Indian supplier sells goods **to a merchant exporter** who exports them within 90 days. Example below. | Purchase Invoice, GST 90-Day Tracker |
| **CHA** | Customs House Agent. Files the shipping bill with customs. | Export Shipment → documents |
| **Forwarder** | Books space on the ship and issues the bill of lading. | Export Shipment → documents |
| **Shipping Bill (SB)** | The customs export declaration. Its date is the official export date. | Export Shipment |
| **Bill of Lading (BL)** | The shipping line's receipt for the goods. Draft BL first, then Final BL. The buyer needs it to collect the goods, so we send it only after the balance is paid or secured. | Export Shipment → documents |
| **Certificate of Origin (COO)** | Says the goods are from India; lets the buyer pay lower import duty. | Export Shipment → documents |
| **Phyto certificate** | Plant health certificate for seeds and spices. | Export Shipment → documents |
| **Loading sheet** | List of containers, seal numbers, bags and weights loaded. | Container Loading Sheet |
| **EEFC account** | A bank account in USD. Buyer payments land here. | Bank: EEFC USD |
| **BRC / eBRC** | Bank Realisation Certificate: the bank's proof that export money arrived. RBI wants it within **9 months** of export. | BRC Management |
| **RoDTEP** | Government refund of hidden taxes in exported goods, a % of FOB value, given as an e-scrip that can be used to pay customs duty or sold. | Rodtep Claim, Control Tower → "Money due from government" |
| **Duty drawback** | Refund of customs duty on imported inputs. Not used here: our goods are Indian farm produce. | — |
| **IEC** | Import Export Code: the company's export licence number. | Company |

---

## 3. Worked example: the 0.1% GST rate

**The rule (plain words).** Normally cumin bought in India carries **5% GST**. If the buyer is a *merchant exporter* who will export the goods, the supplier may charge only **0.1%** (0.05% CGST + 0.05% SGST, or 0.1% IGST from another state). Source: Notifications 40/2017 and 41/2017 Central Tax (Rate), 23 Oct 2017.

**The conditions** (what the client will ask about):

1. We must **export the goods within 90 days** of the supplier's invoice.
2. The supplier's GSTIN and invoice number must be on our **shipping bill**.
3. We send a copy of the shipping bill (and export proof) to the supplier.
4. We are registered with an Export Promotion Council or Commodity Board (e.g. Spices Board).

**If we miss the 90 days**, the supplier owes the normal 5% and charges us the difference. That is why the demo has the **GST 90-Day Tracker** and the red/amber alerts.

**Real numbers from the demo — order TF-08**
Purchase Invoice **PINV-26-00008**, supplier *Saurvali Agri Commodities*, 12 Dec 2026, 14 MT Cumin Seeds at ₹2,07,000 per MT:

| | At 0.1% (what we pay) | At normal 5% |
|---|---:|---:|
| Goods value | ₹28,98,000 | ₹28,98,000 |
| CGST | ₹1,449 (0.05%) | ₹72,450 (2.5%) |
| SGST | ₹1,449 (0.05%) | ₹72,450 (2.5%) |
| **Total to the supplier** | **₹29,00,898** | **₹30,42,900** |

**Say:** "On one container we pay ₹2,898 of GST instead of ₹1,44,900. That is **₹1,42,002 that is not stuck** waiting for a GST refund. Across a year of shipments, that is a lot of working capital. The catch is the 90 days, and the system watches that for you."

**Show:**
1. Open PINV-26-00008 → Items: the tax template is *GST 0.1% Merchant Export*. Taxes table: CGST ₹1,449 and SGST ₹1,449. (The template header says 9%, but the item's 0.1% template overrides it; the amounts are what matter.)
2. Open **GST 90-Day Tracker** → the row for TF-08: export date, days left, colour.
3. On the Control Tower, the "To do today" list shows *"Export goods of PINV-26-00007 (0.1% GST) — 10 days left"* in amber.

---

## 4. Worked example: why sales tax is empty (LUT)

Open any export quotation, e.g. **SAL-QTN-2026-00006**. The Taxes table is empty and a green banner says *No GST on this export*.

**Say:** "Exports are zero-rated. TrusFarm files a LUT every year, so it exports without charging IGST and without paying it first and claiming a refund later. The system recognises an overseas buyer and leaves the tax table empty on purpose. Each item is marked *Zero-Rated*, so it goes into the GST return correctly."

---

## 5. BRC in one example

Order **TF-01**: invoice USD 37,100. Buyer paid a USD 11,130 advance and later the USD 25,970 balance.

- When the Sales Invoice was submitted, a **BRC Management** record was created by itself.
- Each bank receipt is added with its BRC number. When the received amount equals the invoice (USD 37,100), status becomes **Completed**.
- **Say:** "The bank and RBI want proof that every export got paid within 9 months. Here you see at a glance which invoices are still open. The Control Tower card *Export money still to come in* shows how long each one has been out."

---

## 6. The Control Tower (live)

Open: **http://localhost:8000/app/trusfarm-control-tower** (sidebar → *TrusFarm Control Tower*).
Every number is read live from the documents. Click any number to see the rows behind it and open them in ERPNext.

| Card | What to say |
|---|---|
| Score (top right) | "One number for the health of the business. It drops for overdue money, late documents, close GST deadlines and late ships. Hover it to see why." |
| Sales / Cash / Customers owe / We owe suppliers | "The four numbers an owner checks every morning." |
| Profit margin | "Margin on shipments of the last 90 days, after transport, CHA and freight." |
| Days to get paid | "How fast buyers actually pay us." |
| To do today | "The system's to-do list: money to chase, documents late, GST deadlines, RoDTEP to claim. Click one to go straight to it." |
| Cash for the next 30 days | "Bank today, plus what customers should pay, minus what we owe suppliers." |
| GST | "Exports carry no IGST under LUT. The GST we pay suppliers at 0.1% is credit." |
| Export money still to come in | "Grouped by how long since shipping. The red column is past the RBI 9-month limit." |
| Money due from government | "RoDTEP earned but not yet claimed, and the scheme's end date." |
| Shipments on the way | "Each container from loading to arrival, with today marked." |
| Where we sell | "Export sales by country." |

The old Exim Control Tower link (/app/control-tower) now opens this live page.

---

## 7. Questions the client may ask

| Question | Short answer |
|---|---|
| "What if we miss the 90 days for 0.1% GST?" | The supplier must pay the normal 5% and will charge us the difference. The tracker turns amber 15 days before (changeable in TrusFarm Export Settings) and red when late. |
| "Can it handle LC (letter of credit) payments?" | Yes, payment terms and *Letter of Credit* as a mode of payment; the demo uses advance + balance against BL. |
| "Does it file e-invoice / e-waybill?" | India Compliance supports it; it is switched off in this demo on purpose. |
| "Where do exchange-rate gains go?" | ERPNext posts the difference between the invoice rate and the receipt rate to Exchange Gain/Loss automatically. |
| "Who sees what?" | Roles: owner sees everything; export team sees orders and shipments; accounts sees money. |
| "Can documents be attached?" | Yes, every document row on the shipment takes a file; late ones show up in *Documents Due*. |
