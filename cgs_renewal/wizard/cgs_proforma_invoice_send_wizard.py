from odoo import models
from odoo.exceptions import ValidationError

class CgsProformaInvoiceSendWizard(models.TransientModel):
    _name = 'cgs.proforma.invoice.send.wizard'

    def action_send_proforma_invoice(self):
        selected_proformas = self.env['cgs.proforma.invoice'].browse(
            self._context.get('active_ids', [])
        )
        self._validate_selections(selected_proformas)
        for proforma in selected_proformas:
            proforma.action_send_mail(manual=True)
        return {'type': 'ir.actions.act_window_close'}

    def _validate_selections(self, proforma_ids):
        for proforma in proforma_ids:
            if proforma.state == 'cancel':
                raise ValidationError('Cancelled proforma invoices cannot be sent.')

            if not proforma.partner_id.email:
                raise ValidationError(f'Unable to email proforma: {proforma.name}  Contact: {proforma.partner_id.name} does not have email defined.'
                                      f'Please remove this proforma from selections or define an email address for this contact.')

