import base64
import io

import boto3

from odoo import models, fields
from odoo.addons.cgs.const import EVIDENCE_TYPE_STATUSES
from odoo.addons.cgs_fulfillment.const import EVIDENCE_PATH_S3


class CgsEntityDocumentMixin(models.AbstractModel):
    _name = "cgs.entity.document.mixin"
    _description = "Entity document mixin model"

    visible_type = fields.Char(string="Type", compute='_compute_default_type')

    def _compute_default_type(self):
        for record in self:
            record.visible_type = ""
            if record.type:
                result = next((status[1] for status in EVIDENCE_TYPE_STATUSES if status[0] == record.type), "")
                record.visible_type = result
            else:
                if record.fulfillment_workflow_id:
                    record.visible_type = record.fulfillment_workflow_id.product_template_id.name

    def upload_entity_document_to_s3(self, attachment, entity, add_additional_dir=False, name=False):
        """
        Uploads files associated with entity documents to S3
        :param attachment: the ir_attachment record associated with the file data
        :param entity: the associated entity
        :param add_additional_dir: if true adds an additional directly to the S3 path based on the record's id
        :param name: optional name of the file if it is stored separate from the attachment reccord
        :return:
        """
        if not attachment.s3_path or attachment.s3_path == '':
            file_data = base64.b64decode(attachment.datas)
            file_obj = io.BytesIO(file_data)

            jurisdiction_display_name = entity.domestic_jurisdiction_id.name \
                if entity and entity.domestic_jurisdiction_id.name else 'unknown_dom_jur'

            additional_dir = f'{self.id}/' if add_additional_dir else ''
            name = name if name else attachment.name

            filename = EVIDENCE_PATH_S3 + '/' + jurisdiction_display_name + '/' + additional_dir + name

            self._upload_file_object(file_obj, filename)
            attachment.update({
                's3_path': filename
            })

    def _upload_file_object(self, file_obj, filename):
        config = self.env['ir.config_parameter'].sudo()
        s3 = boto3.client('s3')
        bucket_name = config.get_param('cgs_autograph_integration.evidence_s3_bucket')
        s3.upload_fileobj(file_obj, bucket_name, filename)
