from odoo import models, fields, api


class Partner(models.Model):
    _inherit = 'res.partner'

    exception_email_template_unit_id = fields.Many2one('mail.template', string='Exception Email Template - Unit',
                                                       config_parameter='cgs_fulfillment.exception_email_unit_template_id')
    exception_email_template_dba_id = fields.Many2one('mail.template', string='Exception Email Template - DBA',
                                                      config_parameter='cgs_fulfillment.exception_email_dba_template_id')
    exception_email_template_boat_id = fields.Many2one('mail.template', string='Exception Email Template - Boat',
                                                       config_parameter='cgs_fulfillment.exception_email_boat_template_id')

    exception_reminder_email_template_unit_id = fields.Many2one('mail.template',
                                                                string='Exception Reminder Email Template - Unit',
                                                                config_parameter='cgs_fulfillment.exception_reminder_email_unit_template_id')
    exception_reminder_email_template_dba_id = fields.Many2one('mail.template',
                                                               string='Exception Reminder Email Template - DBA',
                                                               config_parameter='cgs_fulfillment.exception_reminder_email_dba_template_id')
    exception_reminder_email_template_boat_id = fields.Many2one('mail.template',
                                                                string='Exception Reminder Email Template - Boat',
                                                                config_parameter='cgs_fulfillment.exception_reminder_email_boat_template_id')

    exception_email_template_ucc_id = fields.Many2one('mail.template',
                                                      string='Exception Reminder Email Template - UCC',
                                                      config_parameter='cgs_fulfillment.exception_email_ucc_template_id')

    ar_filer_id = fields.Many2one('res.users', string='Annual Report Filer', tracking=True, check_company=True,
                                  domain=lambda self: self._get_specialist_domain())

    def _get_specialist_domain(self):
        fulfillment_group = self.env.ref("cgs_fulfillment.cgs_fulfillment")
        return f"""[
            ('groups_id', 'in', {fulfillment_group.ids}),
            ('company_ids', 'in', [company_id])
        ]"""

    def write(self, vals):
        res = super().write(vals)
        if 'ar_filer_id' in vals:
            for account in self:
                if account.ar_filer_id:
                    ar_product_category = self.env.ref('cgs.product_category_annual_report_filings')
                    self.env['cgs.fulfillment.workflow'].search([
                        ('account_id', '=', self.id),
                        ('specialist_id', '=', False),
                        ('status', 'in', ['ready', 'action_required', 'waiting_for_client']),
                        ('product_template_id.categ_id', '=', ar_product_category.id),
                    ]).write({'specialist_id': self.ar_filer_id.id})
        return res
