from odoo import models, fields
from odoo.addons.cgs.const import PRODUCT_NAME_EIN_DOMESTIC


class Entity(models.Model):
    _inherit = "cgs.entity"

    def _cleanup_ssn(self, company_ids=None):
        ninety_days_ago = fields.Datetime.subtract(fields.Datetime.today(), days=90)
        # 1ST GROUP: Entities with completed or cancelled EIN orders
        ein_orders = self.env["cgs.fulfillment.workflow"].search(
            [
                ("product_template_id", "=", PRODUCT_NAME_EIN_DOMESTIC),
                ("entity_id.ssn", "!=", False),
                ("entity_id.ssn", "!=", ""),
            ]
        )
        open_ein_orders = ein_orders.filtered_domain(
            [
                ("status", "not in", ("complete", "cancelled")),
                ("order_id.state", "not in", ["draft", "cancel", "sent"]),
            ]
        )
        to_cleanup = ein_orders.entity_id - open_ein_orders.entity_id

        # 2ND GROUP: Entities with open EIN orders with more than 90 since last status update.
        active_ein_orders = open_ein_orders.filtered_domain(
            [("status_updated_timestamp", ">=", ninety_days_ago)]
        )
        to_cleanup += open_ein_orders.entity_id - active_ein_orders.entity_id

        # 3RD GROUP: Entities created 90 days ago without EIN order.
        to_cleanup += self.search(
            [
                ("ssn", "!=", False),
                ("ssn", "!=", ""),
                ("create_date", "<", ninety_days_ago),
                ("id", "not in", ein_orders.entity_id.ids),
            ]
        )

        # Apply company filter if it is any.
        if company_ids:
            to_cleanup = to_cleanup.filtered_domain([("company_id", "in", company_ids)])

        to_cleanup.ssn = ""
