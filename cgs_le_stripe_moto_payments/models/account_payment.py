# -*- coding: utf-8 -*-
from odoo import models, _


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    def _prepare_move_line_default_vals(self, write_off_line_vals=None):
        res = super()._prepare_move_line_default_vals(write_off_line_vals)
        # XXX: Never use the payment reference as label, ese the default label
        # (this is a readable value) we ensure to show the payment reference
        # in a related column.
        if self.payment_reference:
            payment_display_name = self._prepare_payment_display_name()
            default_line_name = self.env['account.move.line']._get_default_line_name(
                _("Internal Transfer") if self.is_internal_transfer else
                payment_display_name['%s-%s' % (self.payment_type, self.partner_type)],
                self.amount,
                self.currency_id,
                self.date,
                partner=self.partner_id,
            )
            # XXX: Super may return a third line, but that should be the Write-off
            # line and odoo has a specific way to name that line, we don't
            # want override that name, just the first two.
            # The first two lines are the complemented credit and debit,
            # so we use the same name, the internal transfers never use the
            # payment reference for liability line (first row).
            if not self.is_internal_transfer:
                res[0]["name"] = default_line_name
            res[1]["name"] = default_line_name
        return res
