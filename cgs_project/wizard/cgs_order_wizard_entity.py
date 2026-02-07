from odoo import models, fields, api
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_OTHER, ORDER_TEMPLATE_FORMATION, ORDER_TEMPLATE_DBA, \
    ORDER_TEMPLATE_DOCUMENTS, ORDER_TEMPLATE_QUALIFICATIONS, ORDER_TEMPLATE_RENEWALS, ORDER_TEMPLATE_UCC, ORDER_TEMPLATE_AUDIT


class CgsOrderWizardEntity(models.TransientModel):
    _inherit = 'cgs.order.wizard.entity'

    project_id = fields.Many2one('cgs.project', string='Project', required=False, domain=[('status', '!=', 'Complete')])

    project_type_id = fields.Many2one('cgs.project.type', compute='_compute_project_type_id')

    @api.onchange('order_template')
    def _compute_project_type_id(self):
        template_project_type_mapping = {
            ORDER_TEMPLATE_FORMATION: 'cgs_project.project_type_05',
            ORDER_TEMPLATE_QUALIFICATIONS: 'cgs_project.project_type_04',
            ORDER_TEMPLATE_DOCUMENTS: 'cgs_project.project_type_08',
            ORDER_TEMPLATE_RENEWALS: 'cgs_project.project_type_09',
            ORDER_TEMPLATE_OTHER: 'cgs_project.project_type_10',
            ORDER_TEMPLATE_UCC: 'cgs_project.project_type_11',
            ORDER_TEMPLATE_DBA: 'cgs_project.project_type_12',
            ORDER_TEMPLATE_AUDIT: 'cgs_project.project_type_13'
        }
        for record in self:
            project_type_xml_id = template_project_type_mapping.get(record.order_template)
            record.project_type_id = self.env.ref(project_type_xml_id).id if project_type_xml_id else None
