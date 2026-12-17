"""Lead data for the demo, so the Lead list and Lead form are not blank.

- fills the empty visible fields on the demo leads that already exist (job title, phones, website,
  city, source, owner) without overwriting anything already filled;
- adds 10 more leads in different countries, industries, sources and statuses;
- adds notes, follow-up ToDos and calendar Events, which show on the lead's Notes and Activities tabs.

All people, companies, emails (example.com), websites (.example) and phone numbers (555) are
fictional. Safe to run twice. Everything is tagged with a Demo Ref, so `demo-data reset` removes it.
"""

import frappe
from frappe.utils import add_days, add_to_date, get_datetime, now_datetime, today

OWNER = "Administrator"
REF = "TF-PIPE"

# email: job title, mobile, website, city, state, source, notes
DETAILS = {
	"trade.lionbay@example.com": ("Purchase Manager", "+65 8555 0101", "lionbay.example", "Singapore", "", "Exhibition",
		["Met at the spice pavilion. Buys Singapore-quality cumin, 1 to 2 containers a month."]),
	"ingrid.holm@example.com": ("Procurement Lead", "+46 70 555 0142", "fjordmill.example", "Gothenburg", "Västra Götaland", "Reference",
		["Referred by a feed mill in Denmark. Needs guar meal and guar gum for animal feed binders.",
		 "Asked for a 99.50% purity guar gum price, CIF Gothenburg, 18 MT trial."]),
	"camila.rojas@example.com": ("Head of Sourcing", "+56 9 5550 3311", "andeviapharma.example", "Santiago", "Santiago Metropolitan", "Exhibition",
		["Pharma grade guar gum and fennel extract. Needs CoA and GMP statement before sampling."]),
	"pieter.botha@example.com": ("Operations Director", "+27 82 555 0178", "karoopressworks.example", "Paarl", "Western Cape", "Cold Calling",
		["Oil extraction plant. Interested in hulled sesame seeds for cold-pressed oil, 40 MT a quarter."]),
	"claire.dubois@example.com": ("Product Developer", "+1 514 555 0119", "lumeriabotanics.example", "Montreal", "Quebec", "Advertisement",
		["Cosmetics: wants sesame and fennel seed oils for skin care. Small lots first, 5 MT."]),
	"omar.farouk@example.com": ("Import Manager", "+20 10 5550 2234", "deltagrain.example", "Alexandria", "Alexandria", "Campaign",
		["Food distributor. Compares coriander Eagle with Egyptian origin. Price sensitive."]),
}

# first, last, company, country, city, industry, source, status, job title, mobile, note
NEW_LEADS = [
	("Lukas", "Brenner", "Gewürzhaus Nordwerk GmbH", "Germany", "Hamburg", "Food, Beverage & Tobacco", "Exhibition", "Interested", "Category Buyer", "+49 151 5550 4410",
		"Wants Europe-quality cumin and fennel, steam sterilised. Sample sent, waiting for lab result."),
	("Amelia", "Hart", "Thornbury Fine Foods Ltd", "United Kingdom", "Leeds", "Retail & Wholesale", "Reference", "Replied", "Buying Manager", "+44 7700 555 312",
		"Replied to the price list. Asked for private-label 500 g packs of coriander."),
	("Faisal", "Al-Harbi", "Najdia Trading Est.", "Saudi Arabia", "Riyadh", "Grocery", "Exhibition", "Interested", "General Manager", "+966 50 555 0187",
		"Gulf-quality cumin and fennel for Ramadan season. Wants delivery before February."),
	("Mei Ling", "Ong", "Seri Rasa Food Industries Sdn Bhd", "Malaysia", "Johor Bahru", "Manufacturing", "Cold Calling", "Open", "Purchasing Executive", "+60 12 555 0193",
		"Curry powder maker. Uses coriander and cumin, 3 containers a month from two suppliers."),
	("Kenji", "Sato", "Hanamori Shokuhin KK", "Japan", "Osaka", "Food, Beverage & Tobacco", "Advertisement", "Lead", "Import Coordinator", "+81 90 5550 2218",
		"Asked about sesame seeds natural, Japan residue limits. Needs MRL test report."),
	("Grace", "Wanjiru", "Rift Valley Feeds Ltd", "Kenya", "Nakuru", "Animal Feed", "Mass Mailing", "Lead", "Procurement Officer", "+254 712 555 044",
		"Replied to the mailer about peanut meal and guar meal for poultry feed."),
	("Tanvir", "Rahman", "Padma Agro Foods Ltd", "Bangladesh", "Dhaka", "Agriculture", "Walk In", "Open", "Director", "+880 1711 555 902",
		"Visited the Unjha office. Looking for cumin and coriander for retail packing."),
	("Youssef", "Benali", "Atlas Oleo SARL", "Morocco", "Casablanca", "Oil Extraction", "Reference", "Replied", "Plant Manager", "+212 661 555 078",
		"Peanut oil mill. Asked for Bold and Java peanuts, 60/70 count, price per MT CIF Casablanca."),
	("Olivia", "Grant", "Southern Cross Health Pty Ltd", "Australia", "Brisbane", "Pharmaceuticals", "Campaign", "Interested", "Supply Chain Lead", "+61 412 555 260",
		"Needs pharma-grade guar gum 99.90% purity. Asked for a 1 MT trial and full documents."),
	("Marek", "Nowak", "Wisła Przyprawy Sp. z o.o.", "Poland", "Kraków", "Retail & Wholesale", "Cold Calling", "Do Not Contact", "Owner", "+48 601 555 117",
		"Asked not to be contacted again: buys only through a German importer."),
]

# lead email: follow-up (ToDo) description, days from today, priority
FOLLOW_UPS = {
	"ingrid.holm@example.com": ("Send guar gum 99.50% price, CIF Gothenburg, 18 MT", 1, "High"),
	"lukas.brenner@example.com": ("Chase lab result for the cumin sample", -2, "High"),
	"faisal.al-harbi@example.com": ("Send Gulf-quality cumin offer before Ramadan", 2, "Medium"),
	"camila.rojas@example.com": ("Share CoA and GMP statement", 3, "Medium"),
	"youssef.benali@example.com": ("Quote Bold and Java peanuts CIF Casablanca", 0, "Medium"),
	"olivia.grant@example.com": ("Arrange 1 MT trial lot of guar gum 99.90%", 5, "Low"),
}
# lead email: event subject, days from today, hour
EVENTS = {
	"pieter.botha@example.com": ("Video call: hulled sesame for cold-pressed oil", 2, 15),
	"faisal.al-harbi@example.com": ("Meeting at Gulf food fair stand", 9, 11),
	"amelia.hart@example.com": ("Call: private-label coriander packs", 1, 16),
}


def email_for(first, last):
	return f"{first}.{last}".lower().replace(" ", "").replace("ł", "l").replace("ü", "u") + "@example.com"


def website_for(company):
	word = company.split()[0].lower()
	for a, b in (("ü", "u"), ("ł", "l"), ("ś", "s"), ("ż", "z"), ("-", "")):
		word = word.replace(a, b)
	return f"{word}.example"


def run():
	frappe.flags.mute_emails = True
	frappe.flags.demo_ref = REF
	try:
		fill_existing()
		add_new()
		add_notes()
		add_activities()
	finally:
		frappe.flags.demo_ref = None
	frappe.db.commit()
	print(f"Leads: {frappe.db.count('Lead')}; with notes: {len(set(frappe.get_all('CRM Note', filters={'parenttype': 'Lead'}, pluck='parent')))}; "
		f"open follow-ups: {frappe.db.count('ToDo', {'reference_type': 'Lead', 'status': 'Open'})}; events: {frappe.db.count('Event', {'demo_ref': REF})}")


def fill_existing():
	for email, (job, mobile, website, city, state, source, _notes) in DETAILS.items():
		name = frappe.db.get_value("Lead", {"email_id": email})
		if not name:
			continue
		lead = frappe.get_doc("Lead", name)
		values = {"job_title": job, "mobile_no": mobile, "whatsapp_no": mobile, "website": website, "city": city, "state": state,
			"utm_source": source, "lead_owner": OWNER}
		changed = False
		for field, value in values.items():
			if value and not lead.get(field):
				lead.set(field, value)
				changed = True
		if changed:
			lead.save()


def add_new():
	for first, last, company, country, city, industry, source, status, job, mobile, _note in NEW_LEADS:
		email = email_for(first, last)
		if frappe.db.exists("Lead", {"email_id": email}):
			continue
		if not frappe.db.exists("Industry Type", industry):
			frappe.get_doc({"doctype": "Industry Type", "industry": industry}).insert()
		frappe.get_doc(
			{
				"doctype": "Lead", "first_name": first, "last_name": last, "company_name": company, "country": country, "city": city,
				"industry": industry, "utm_source": source, "status": status, "job_title": job, "mobile_no": mobile, "whatsapp_no": mobile,
				"email_id": email, "website": website_for(company), "lead_owner": OWNER, "company": "TrusFarm",
			}
		).insert()


def lead_notes():
	out = {email: notes for email, (*_, notes) in DETAILS.items()}
	for first, last, *_rest, note in NEW_LEADS:
		out[email_for(first, last)] = [note]
	return out


def add_notes():
	for email, notes in lead_notes().items():
		name = frappe.db.get_value("Lead", {"email_id": email})
		if not name:
			continue
		lead = frappe.get_doc("Lead", name)
		have = {n.note for n in lead.notes}
		new = [n for n in notes if n not in have]
		if not new:
			continue
		for i, note in enumerate(new):
			lead.append("notes", {"note": note, "added_by": OWNER, "added_on": add_to_date(now_datetime(), days=-(len(new) - i) * 3)})
		lead.save()


def add_activities():
	for email, (text, days, priority) in FOLLOW_UPS.items():
		lead = frappe.db.get_value("Lead", {"email_id": email})
		if lead and not frappe.db.exists("ToDo", {"reference_type": "Lead", "reference_name": lead, "description": text}):
			frappe.get_doc(
				{"doctype": "ToDo", "allocated_to": OWNER, "description": text, "reference_type": "Lead", "reference_name": lead,
				 "date": add_days(today(), days), "priority": priority, "status": "Open", "assigned_by": OWNER}
			).insert(ignore_permissions=True)
	for email, (subject, days, hour) in EVENTS.items():
		lead = frappe.db.get_value("Lead", {"email_id": email})
		if lead and not frappe.db.exists("Event", {"subject": subject}):
			start = get_datetime(f"{add_days(today(), days)} {hour:02d}:00:00")
			event = frappe.get_doc(
				{"doctype": "Event", "subject": subject, "event_type": "Public", "event_category": "Call" if "call" in subject.lower() else "Meeting",
				 "starts_on": start, "ends_on": add_to_date(start, hours=1), "status": "Open",
				 "event_participants": [{"reference_doctype": "Lead", "reference_docname": lead}]}
			)
			if event.meta.has_field("send_reminder"):
				event.send_reminder = 0
			event.insert(ignore_permissions=True)
