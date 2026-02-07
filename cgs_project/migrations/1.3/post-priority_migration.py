from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import ORDER_PRIORITY

PRIORITY_MAPPING = {label.lower(): value for value, label in ORDER_PRIORITY}
# Old to new priority mapping
OLD_TO_NEW_PRIORITY = {
    '40': '10',  # Urgent
    '30': '20',  # High
    '20': '30',  # Medium
    '10': '40',  # Low
}

def migrate(cr, version):
    """Updates priority field in cgs.project from string to integer."""

    env = api.Environment(cr, SUPERUSER_ID, {})
    Project = env['cgs.project']

    # Search all projects with string priorities
    projects = Project.search([])

    for project in projects:
        priority_str = (project.priority or '').lower()
        int_priority = PRIORITY_MAPPING.get(priority_str, None)
        if int_priority is not None:
            project.priority = int_priority
        else:
            # Optional: If needed, you can also handle unexpected values
            project.priority = None

    SaleOrder = env['sale.order']

    orders = SaleOrder.search([('order_priority', '!=', False)])

    for order in orders:
        current_priority = order.order_priority
        new_priority = OLD_TO_NEW_PRIORITY.get(current_priority, None)
        if new_priority:
            order.order_priority = new_priority
