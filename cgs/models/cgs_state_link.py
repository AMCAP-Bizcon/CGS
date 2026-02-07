import re
from odoo import models, fields, api
from odoo.addons.cgs.const import STATE_LINK_TYPE
from odoo.exceptions import ValidationError


class CgsStateLink(models.Model):
    _name = "cgs.state.link"
    _description = "State Links"
    _rec_name = "link_type"
    _sql_constraints = [
        ('state_link_type_uniq', 'UNIQUE(state_id, link_type)',
         'A state will have only one link per type.')
    ]

    state_id = fields.Many2one('res.country.state', required=True)
    link_type = fields.Selection(selection=STATE_LINK_TYPE, required=True)
    link = fields.Char(required=True)

    @api.constrains('link')
    def _check_website_url(self):
        url_regex = re.compile(
            r'https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*)')
        for record in self:
            if record.link and not url_regex.match(record.link):
                raise ValidationError("Please enter a valid URL starting with http:// or https://")

    def get_state_link(self, link_type, state_name):
        record = self.search([
            ('link_type', '=', link_type),
            ('state_id.name', '=', state_name),
        ], limit=1)
        return record.link if record else ''

    def get_duplicate_form_view(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Duplicate',
            'view_mode': 'form',
            'res_model': self._name,
            'target': 'current',
            'context': {'default_state_id': self.state_id.id, 'default_link': self.link},
        }
