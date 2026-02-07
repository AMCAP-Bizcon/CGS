import logging
from odoo import models, fields, registry, api
_logger = logging.getLogger(__name__)

class EntityDBA(models.Model):
    _inherit = 'cgs.entity.dba'

    dba_rule_id = fields.Many2one('cgs.dba.rules', string='DBA Rule', compute='_compute_dba_rule_id', store=False)

    dba_jurisdiction_id = fields.Many2one(related='dba_rule_id.jurisdiction_id', readonly=True, store=False)
    dba_signature_requirement = fields.Selection(related='dba_rule_id.signature_requirement', readonly=True,
                                                 store=False)
    dba_term = fields.Selection(related='dba_rule_id.term', readonly=True, store=False)
    dba_filing_type = fields.Selection(related='dba_rule_id.filing_type', readonly=True, store=False)
    dba_original_signature = fields.Boolean(related='dba_rule_id.original_signature', readonly=True, store=False)
    dba_address_requirement = fields.Selection(related='dba_rule_id.address_requirement', readonly=True, store=False)
    dba_name_availability = fields.Selection(related='dba_rule_id.name_availability', readonly=True, store=False)
    dba_notes = fields.Text(related='dba_rule_id.notes', readonly=True, store=False)

    @api.depends('jurisdiction_id')
    def _compute_dba_rule_id(self):
        for rec in self:
            rule = self.env['cgs.dba.rules'].search([('jurisdiction_id', '=', self.jurisdiction_id.id)], limit=1)
            rec.dba_rule_id = rule if rule else False