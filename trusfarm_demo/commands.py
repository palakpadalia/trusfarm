"""bench --site trusfarm.local demo-data create | reset | check"""

import click
from frappe.commands import get_site, pass_context


@click.command("demo-data")
@click.argument("action", type=click.Choice(["create", "reset", "check"]))
@click.option("--yes", is_flag=True, help="reset without asking (for scripts)")
@pass_context
def demo_data(context, action, yes=False):
	"""Create, check or reset the TrusFarm demo transactions (records with a Demo Ref)."""
	import frappe

	site = get_site(context)
	frappe.init(site)
	frappe.connect()
	try:
		from trusfarm_demo.demo import mock_checks, mock_data

		if action == "create":
			mock_data.create()
		elif action == "check":
			mock_checks.run()
		else:
			records, by_doctype, by_ref = mock_data.reset_counts()
			if not records:
				click.echo("Nothing to reset: no record has a Demo Ref.")
				return
			click.echo(f"Records with a Demo Ref on {site}: {len(records)}")
			for ref, count in sorted(by_ref.items()):
				click.echo(f"  {ref:<10} {count}")
			click.echo("By document type:")
			for doctype, count in sorted(by_doctype.items()):
				click.echo(f"  {doctype:<26} {count}")
			click.echo("Masters (customers, suppliers, items, accounts, settings) stay.")
			if not yes and not click.confirm("Cancel and delete all of these?", default=False):
				click.echo("Nothing changed.")
				return
			mock_data.reset(confirmed=True)
			left = len(mock_data.demo_records())
			click.echo(f"Done. Records with a Demo Ref left: {left}")
	finally:
		frappe.destroy()


commands = [demo_data]
