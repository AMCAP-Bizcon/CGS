from odoo import models, fields, api


class CgsEntityDocumentMixin(models.AbstractModel):
    _inherit = "cgs.entity.document.mixin"

    gems_date_sent = fields.Datetime(string="Date Sent to GEMS")

