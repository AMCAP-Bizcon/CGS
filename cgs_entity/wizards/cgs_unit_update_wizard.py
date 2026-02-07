from odoo import fields, models
from odoo.exceptions import ValidationError
from datetime import date

class CgsUnitUpdateWizard(models.TransientModel):
    _name = 'cgs.unit.update.wizard'
    _description = 'Unit Update Wizard'

    next_filing_date = fields.Date(string='Next Filing Date')

    def action_update_next_filing_date(self):
        selected_ids = self._context.get('active_ids', [])
        if len(selected_ids) < 10000:

            selected_units = self.env['cgs.entity.unit'].browse(selected_ids)

            if self.next_filing_date:
                selected_units.update({'next_filing_date': self.next_filing_date, 'next_filing_date_updated_on': date.today(), 'ar_applicable': 'yes'})
            else:
                raise ValidationError('Please select next filing date.')

        else:
            raise ValidationError('Please select less than 10,000 units before updating.')

        return {'type': 'ir.actions.act_window_close'}
