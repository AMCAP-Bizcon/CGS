import logging

from odoo import models, api, fields

_logger = logging.getLogger(__name__)


class IrAttachment(models.Model):

    _inherit = "ir.attachment"

    s3_path = fields.Char(default=None, string='S3 path')

    @api.model_create_multi
    def create(self, vals_list):
        # This extension is intended to handle attachment uploads that are being attached to fulfillment records
        # and automatically create evidence records associated with these attachments
        for vals in vals_list:

            res_model = vals.get('res_model')
            if res_model and res_model.startswith('cgs.fulfillment') and not res_model.startswith(
                    ('cgs.fulfillment.mail.compose', 'cgs.fulfillment.email.vendor.kit')):
                res_id = vals.get('res_id')
                name = vals.get('name')
                datas = vals.get('datas')

                fulfillment = self.env[res_model].browse([res_id])

                attachment = self.env['ir.attachment'].create({
                    'name': name,
                    'type': 'binary',
                    'datas': datas,
                    'res_model': 'cgs.entity.evidence',
                })

                fulfillment._create_evidence(attachment)
                return attachment
            else:
                return super(IrAttachment, self).create(vals_list)




