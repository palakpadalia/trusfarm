app_name = "trusfarm_demo"
app_title = "TrusFarm Export"
app_publisher = "Flitz Interactive"
app_description = "Merchant export operations for TrusFarm on ERPNext, India Compliance and Exim"
app_email = "info@example.com"
app_license = "mit"

# Apps
# ------------------

required_apps = ["erpnext", "india_compliance", "exim"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "trusfarm_demo",
# 		"logo": "/assets/trusfarm_demo/logo.png",
# 		"title": "TrusFarm Export",
# 		"route": "/trusfarm_demo",
# 		"has_permission": "trusfarm_demo.api.permission.has_app_permission",
# 	}
# ]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `trusfarm_demo/dock/trusfarm_demo/trusfarm_demo.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/trusfarm_demo/css/trusfarm_demo.css"
# app_include_js = "/assets/trusfarm_demo/js/trusfarm_demo.js"

# include js, css files in header of web template
# web_include_css = "/assets/trusfarm_demo/css/trusfarm_demo.css"
# web_include_js = "/assets/trusfarm_demo/js/trusfarm_demo.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "trusfarm_demo/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}
# home screen tile: opens the TrusFarm Control Tower
add_to_apps_screen = [
	{
		"name": app_name,
		"logo": "/assets/trusfarm_demo/images/trusfarm-tile.svg",
		"title": "TrusFarm",
		"route": "/app/trusfarm-control-tower",
	}
]

# the Exim static Control Tower opens the live TrusFarm Control Tower instead
page_js = {"control-tower": "public/js/control_tower_redirect.js"}

# include js in doctype views
doctype_js = {
	"Export Shipment": "public/js/export_shipment.js",
	"Opportunity": "public/js/opportunity.js",
	"BRC Management": "public/js/brc_management.js",
	"Quotation": "public/js/export_tax_note.js",
	"Sales Order": "public/js/export_tax_note.js",
	"Sales Invoice": "public/js/export_tax_note.js",
	"Payment Entry": "public/js/export_tax_note.js",
}

# helpers the export print formats call from Jinja
jinja = {
	"methods": [
		"trusfarm_demo.print_utils.export_print_context",
		"trusfarm_demo.print_utils.purchase_print_context",
		"trusfarm_demo.print_utils.quotation_print_context",
	]
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_kanban_js = {"doctype" : "public/js/doctype_kanban.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "trusfarm_demo/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "trusfarm_demo.utils.jinja_methods",
# 	"filters": "trusfarm_demo.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "trusfarm_demo.install.before_install"
after_install = "trusfarm_demo.setup.customizations.apply"
after_migrate = "trusfarm_demo.setup.customizations.apply"

# Uninstallation
# ------------

# before_uninstall = "trusfarm_demo.uninstall.before_uninstall"
# after_uninstall = "trusfarm_demo.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "trusfarm_demo.utils.before_app_install"
# after_app_install = "trusfarm_demo.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "trusfarm_demo.utils.before_app_uninstall"
# after_app_uninstall = "trusfarm_demo.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "trusfarm_demo.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "trusfarm_demo.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "trusfarm_demo.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["trusfarm_demo.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Quotation": {
		"validate": "trusfarm_demo.quotation.warn_below_minimum_order",
		"after_insert": "trusfarm_demo.trusfarm_export.doctype.export_costing.export_costing.link_quotation",
	},
	"Export Shipment": {"validate": "trusfarm_demo.document_tracker.on_validate"},
	# exim counts every payment on the invoice in each BRC row; set each row to its own payment
	"BRC Management": {
		"before_validate": "trusfarm_demo.brc_fix.set_row_amounts",
		"before_update_after_submit": "trusfarm_demo.brc_fix.set_row_amounts",
	},
	# tag documents created by a demo script with its Demo Ref
	"*": {"before_insert": "trusfarm_demo.demo_ref.tag"},
}

scheduler_events = {
	"daily": ["trusfarm_demo.document_tracker.refresh_late_documents", "trusfarm_demo.export_rules.alerts"],
}

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"trusfarm_demo.tasks.all"
# 	],
# 	"daily": [
# 		"trusfarm_demo.tasks.daily"
# 	],
# 	"hourly": [
# 		"trusfarm_demo.tasks.hourly"
# 	],
# 	"weekly": [
# 		"trusfarm_demo.tasks.weekly"
# 	],
# 	"monthly": [
# 		"trusfarm_demo.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "trusfarm_demo.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "trusfarm_demo.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "trusfarm_demo.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "trusfarm_demo.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["trusfarm_demo.utils.before_request"]
# after_request = ["trusfarm_demo.utils.after_request"]

# Job Events
# ----------
# before_job = ["trusfarm_demo.utils.before_job"]
# after_job = ["trusfarm_demo.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"trusfarm_demo.auth.validate"
# ]

# on_social_login = "trusfarm_demo.auth.on_social_login"

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

