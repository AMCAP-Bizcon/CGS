from odoo import api, fields, models


class CgsVisitStateLinkWizard(models.TransientModel):
    _name = 'cgs.visit.state.link.wizard'
    _description = 'Open State Link in a new tab.'

    state_id = fields.Many2one('res.country.state')

    state_link_ids = fields.One2many('cgs.state.link', compute='_compute_state_link')

    @api.onchange('state_id')
    def _compute_state_link(self):
        for record in self:
            record.state_link_ids = self.env['cgs.state.link'].search([('state_id', '=', self.state_id.id)])
