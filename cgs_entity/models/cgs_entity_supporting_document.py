from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import EVIDENCE_TYPE_STATUSES


class EntitySupportingDocument(models.Model):
    _name = 'cgs.entity.supporting.document'
    _description = 'Supporting Documents'
    _check_company_auto = True
    _order = 'write_date desc'
    _inherit = 'cgs.entity.document.mixin'

    entity_id = fields.Many2one('cgs.entity', string='Entity', required=True, tracking=True)

    account_id = fields.Many2one(related="entity_id.account_id", store=True)

    company_id = fields.Many2one(related='entity_id.company_id', string='Company', store=True, readonly=False)

    file = fields.Binary(attachment=True, tracking=True)

    filename = fields.Char()

    jurisdiction_id = fields.Many2one('res.country.state', domain="[('country_id.code', '=', 'US')]")

    type = fields.Selection(tracking=True, selection=sorted(EVIDENCE_TYPE_STATUSES, key=lambda x: x[1]))

    client_prepared = fields.Boolean(default=False, store=True)

    @api.model_create_multi
    def create(self, vals_list):
        result = super().create(vals_list)
        for record in result:
            attachment = record._get_attachment()
            if attachment:
                record.upload_entity_document_to_s3(attachment, record.entity_id, add_additional_dir=True,
                                                    name=record.filename)
        return result

    def write(self, vals):
        result = super(EntitySupportingDocument, self).write(vals)
        if vals.get('file'):
            for record in self:
                attachment = record._get_attachment()
                if attachment:
                    record.upload_entity_document_to_s3(attachment, record.entity_id, add_additional_dir=True,
                                                        name=record.filename)
        return result

    def _get_attachment(self):
        return self.env["ir.attachment"].sudo().search([("res_model", "=", self._name),
                                                        ("res_id", "=", self.id),
                                                        ("res_field", "=", "file"),
                                                        ('type', '=', 'binary'), ], limit=1)
