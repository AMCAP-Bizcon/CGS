from odoo import api, fields, models, _
import logging

_logger = logging.getLogger(__name__)

class CgsBackgroundJobs(models.Model):
    _inherit = 'cgs.background.jobs'

    project_id = fields.Many2one('cgs.project', string="Project Name", compute='_compute_audit_related_fields', store=True, readonly=True)

    notes = fields.Text(related='project_id.notes')

    @api.depends('record_model_id')
    def _compute_audit_related_fields(self):
        for record in self:
            related = record.record_model_id
            order_id = related if related and related._name == "sale.order" else getattr(related, 'order_id', False)
            record.project_id = record.order_id.project_id.id if order_id and order_id.project_id else False
