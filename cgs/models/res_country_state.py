from odoo import fields, models
from odoo.tools import config


class ResCountryState(models.Model):
    _inherit = 'res.country.state'

    def get_formatted_code(self):
        return f"{self.country_id.code}-{self.code}"
