from odoo import api, models, fields
from odoo.addons.cgs.const import QUOTE_ALREADY_SENT_MSG

class MailWarning(models.TransientModel):
    _inherit = 'cgs.cpup'
    _name = 'cgs.sale.order.mail.warning'


    def hit_action_quotation_send(self):
        sale_order_id = self._context['active_id']
        sale_order = self.env['sale.order'].browse([sale_order_id])
        sale_order.sale_order_sent = False
        return sale_order.action_quotation_send()

    def get_payment_base_url(self):
        return self.env["ir.config_parameter"].sudo().get_param("cgs.payment_base_url")
