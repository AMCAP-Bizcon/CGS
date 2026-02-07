from odoo import models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def check_payment(self):
        is_ready_to_confirm = False
        if self.payment_status == 'paid' or not self.payment_term_id == self.env.ref(
                'account.account_payment_term_immediate'):
            is_ready_to_confirm = True
        elif self.env.user.has_group('cgs_account.cgs_admin_account_manager'):
            is_ready_to_confirm = True

        return is_ready_to_confirm
