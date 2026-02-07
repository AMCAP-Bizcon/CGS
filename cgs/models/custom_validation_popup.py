from odoo import models, fields


class CustomPopup(models.TransientModel):
    _name = 'cgs.cpup'
    _description = 'Custom Popup'

    # ----------------------------------------
    # Main Information
    # ----------------------------------------
    description = fields.Text(string='Description', readonly=True)