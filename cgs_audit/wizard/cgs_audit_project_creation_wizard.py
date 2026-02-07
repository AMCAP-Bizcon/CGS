
from odoo import fields, models, api
from odoo.addons.cgs.const import CRITERIA_ACCOUNT


class CgsAuditProjectCreationWizard(models.TransientModel):
    _name = 'cgs.audit.project.creation.wizard'
    _description = 'Wizard for creating audit project while generating post audit quotes '

    account_id = fields.Many2one('res.partner', string='Account', domain=CRITERIA_ACCOUNT, required=False)
    type_id = fields.Many2one('cgs.project.type', required=True)
    name = fields.Char(string="Project Name")
    display_name = fields.Char(string='Internal Project Name', required=True, readonly=True,
                               compute='_compute_display_name', store=True)
    business_goal = fields.Text(string="Project Notes")
    number = fields.Char(required=True, copy=False, readonly=True, default='New', string='Project #')

    @api.depends('type_id', 'account_id', 'name')
    def _compute_display_name(self):
        return super()._compute_display_name()

    def name_get(self):
        result = []
        for record in self:
            name_components = [record.type_id.name or f'Unknown ({record.id})']
            if record.account_id:
                name_components.append(record.account_id.name)
            if record.name:
                name_components.append(record.name)
            if record.number and record.number != 'New':
                name_components.append(record.number[-4:])
            result.append((record.id, ' - '.join(name_components)))
        return result

    def action_generate_quotes(self):
        new_project = self.env['cgs.project'].create({
            'account_id': self.account_id.id,
            'type_id': self.type_id.id,
            'name': self.name,
            'display_name': self.display_name,
            'business_goal': self.business_goal,
            'parent_id': self.env.context.get('default_parent_id')
        })
        new_project.create_post_audit_orders()