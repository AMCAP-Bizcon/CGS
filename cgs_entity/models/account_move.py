from odoo import models, fields, api
from odoo.addons.cgs.const import MULTIPLE_DISPLAY_TEXT


class AccountMove(models.Model):
    _inherit = 'account.move'

    # This field is intended to be used in the list/tree view since there is concern multiple entity names will not
    # look right in a single table cell
    first_entity_name = fields.Char(compute='_compute_entity_names', string='Entity', default='', store="True")
    # Exclude sections and notes.
    invoice_line_ids = fields.One2many(domain=[("display_type", "=", False),("exclude_from_invoice_tab", "=", False)])

    invoice_type_id = fields.Many2one("cgs.invoice.type")
    bill_group_id = fields.Many2one("cgs.bill.group", compute='_compute_billing_method', store=True)
    billing_method_id = fields.Many2one(
        'subscription.renewal.setting', compute='_compute_billing_method', store=True
    )
    billing_in_arrears_frequency_id = fields.Many2one(
        "subscription.renewal.setting",
        compute="_compute_billing_method",
        store=True,
    )
    customer_invoice_portal_id = fields.Many2one(
        "cgs.customer.invoice.portal", compute='_compute_billing_method', store=True
    )

    @api.depends('line_ids.sale_line_id.entity_id.name')
    def _compute_entity_names(self):
        for account_move in self:
            entities = account_move.line_ids.sale_line_id.entity_id
            first_entity_name = entities[:1].name if entities else ''
            if len(entities) > 1:
                first_entity_name += MULTIPLE_DISPLAY_TEXT
            account_move.first_entity_name = first_entity_name

    @api.depends('partner_id')
    def _compute_billing_method(self):
        billing_in_arrears = self.env.ref("cgs.billing_method_in_arrears")
        for record in self.filtered(lambda item: item.move_type in ('out_invoice', 'out_refund')):
            account = record.partner_id.parent_id
            entities = record.line_ids.sale_line_id.entity_id[:1]
            record.bill_group_id = entities.bill_group_id
            record.customer_invoice_portal_id = account.customer_invoice_portal_id
            if any(s.auto_created or s.auto_convert for s in record.invoice_line_ids.sale_line_ids.order_id):
                record.billing_method_id = account.implied_renewal_billing_method_id
            else:
                record.billing_method_id = account.implied_transactional_billing_method_id
            if record.billing_method_id == billing_in_arrears:
                record.billing_in_arrears_frequency_id = account.implied_billing_in_arrears_frequency_id
            else:
                record.billing_in_arrears_frequency_id = False
