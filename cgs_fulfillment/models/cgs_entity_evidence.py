import pathlib
import re
import uuid

from odoo import models, fields, api, _
from odoo.addons.cgs.const import FILE_SIZE_WARN, FILE_SIZE_WARN_MESSAGE, EVIDENCE_TYPE_STATUSES


class EntityEvidence(models.Model):
    _inherit = 'cgs.entity.evidence'

    fulfillment_workflow_id = fields.Many2one(comodel_name='cgs.fulfillment.workflow')

    @api.onchange('attachment_ids')
    def onchange_attachment(self):
        for attachment in self.attachment_ids:
            if attachment.file_size > FILE_SIZE_WARN:
                return {
                    'warning': {'File Size': _('Information'), 'message': _(FILE_SIZE_WARN_MESSAGE)}
                }

    def _update_filenames(self):
        # To ensure consistent naming of client facing files, fulfillment requires this file naming convention
        # Entityname-jurisdiction-documenttype-number.ext
        # 2022-08-15 Changed to Entityname-jurisdiction-documenttype-HASH.ext
        for evidence in self:
            for attachment in evidence.attachment_ids:
                evidence._set_attachment_name(attachment)


    def _set_attachment_name(self, attachment):
        if self.jurisdiction_id:
            jurisdiction_name = self.jurisdiction_id.name
        else:
            jurisdiction_name = None
        ext = pathlib.Path(attachment.name).suffix
        new_name = self.entity_id.display_name
        if jurisdiction_name:
            new_name = new_name + '-' + jurisdiction_name
        if self.fulfillment_workflow_id:
            new_name = new_name + '-' + self.fulfillment_workflow_id.order_line_id.product_template_id.name
        else:
            new_name = new_name + '-' + self.type
        new_name = new_name + '-' + uuid.uuid4().hex[:4] #Add 4 random chars to end to ensure unique filename
        new_name = new_name.lower()
        # replace spaces with -
        new_name = re.sub("\s+", "-", new_name.strip())
        # remove special chars
        new_name = re.sub('[^a-zA-Z0-9-]', '', new_name)
        new_name = new_name.replace('_', '-')
        new_name = new_name.replace('---', '-')
        new_name = new_name + ext
        attachment.update({'name': new_name})


    @api.model
    def create(self, vals):
        result = super(EntityEvidence, self).create(vals)
        result._update_filenames()
        for record in result:
            if not record.company_id._is_wwi():
                record._upload_evidence_to_s3()
        return result

    def write(self, vals):
        result = super(EntityEvidence, self).write(vals)
        if vals.get('attachment_ids'):
            for record in self:
                record._update_filenames()
                if not record.company_id._is_wwi():
                    record._upload_evidence_to_s3()
        return result

    def _upload_evidence_to_s3(self):
        attachments = self.attachment_ids
        for attachment in attachments:
            self.upload_entity_document_to_s3(attachment, self.fulfillment_workflow_id.entity_id)
