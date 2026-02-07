from odoo import models

class CgsAuditQuoteConfirmation(models.TransientModel):
    _name = 'cgs.audit.quote.confirmation'
    _inherit = 'cgs.cpup'