from odoo import fields, models, exceptions


class CgsFulfillmentVendorAssignment(models.TransientModel):
    _name = 'cgs.fulfillment.vendor.assignment'
    _description = 'Set Fulfillment Vendor Assignment'

    def _get_default_company(self):
        company = self.workflow_model.company_id
        if len(company) > 1:
            raise exceptions.ValidationError(
                "It is not possible to assign vendor to fulfillment lines from different companies."
            )
        return company.id

    vendor_id = fields.Many2one('res.partner', domain="[('cgs_type', '=', 'vendor')]", required=True)
    company_id = fields.Many2one("res.company", default=_get_default_company)

    @property
    def workflow_model(self):
        return self.env['cgs.fulfillment.workflow'].browse(
            self._context.get('active_ids', [])
        )

    def update_assignments(self):
        self.workflow_model.write({"vendor": self.vendor_id})
        return {'type': 'ir.actions.act_window_close'}
