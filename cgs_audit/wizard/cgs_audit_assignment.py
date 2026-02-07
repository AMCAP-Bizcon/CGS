from odoo import fields, models, exceptions


class CgsAuditAssignment(models.TransientModel):
    _name = 'cgs.audit.assignment'
    _description = 'Set Audit Assignment'

    def _get_default_company(self):
        company = self.audit_lines.company_id
        if len(company) > 1:
            raise exceptions.ValidationError(
                "It is not possible to assign specialist to audit from different companies."
            )
        return company.id

    specialist_id = fields.Many2one('res.users', string='Assign To', domain=lambda self: self.env['res.partner']._get_specialist_domain())
    company_id = fields.Many2one("res.company", default=_get_default_company)

    @property
    def audit_lines(self):
        return self.env['cgs.fulfillment.audit'].browse(
            self._context.get('active_ids', [])
        )

    def update_assignments(self):
        for workflow in self.audit_lines:
            workflow.update({"specialist_id": self.specialist_id})
        return {'type': 'ir.actions.act_window_close'}
