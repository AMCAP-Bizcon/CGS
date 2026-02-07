from odoo import fields
from .events import EntityBasedEvent


class EvidenceEvent(EntityBasedEvent):
    name = "EvidenceEvent"

    def _get_event_data(self):
        """
        :param: self
        :return: dictionary of data associated with evidence event
        """
        record = self.record

        data = {
            "data_api_type": "EVIDENCE",
            "gems_entity_id": record.entity_id.gems_entity_id,
            "gems_account_id": record.account_id.gems_account_id,
            "galaxy_entity_id": record.entity_id.id,
            "galaxy_account_id": record.account_id.id,
            "record_id": record.id,
            "entity_name": record.entity_id.name,
            "evidence_type": record.visible_type or None,
            "jurisdiction": record.jurisdiction_id.get_formatted_code() if record.jurisdiction_id else None,
            "date_created": fields.Date.to_string(record.create_date),
            "s3_bucket_name": self._get_s3_bucket(),
            "s3_object_key": self._get_s3_object_key(record),
            "record_model": record._name
        }

        if record.fulfillment_workflow_id:
            data.update({
                "galaxy_unit_id": record.fulfillment_workflow_id.entity_unit_id.id if record.fulfillment_workflow_id.entity_unit_id else None,
                "order_number": record.fulfillment_workflow_id.order_id.name,
                "order_id": record.fulfillment_workflow_id.order_id.id,
                "legacy_id": record.fulfillment_workflow_id.order_id.legacy_id or None
            })
        return data

    def _get_s3_object_key(self, record):
        return record.attachment_ids.s3_path

    def _get_s3_bucket(self):
        config = self.env['ir.config_parameter'].sudo()
        bucket_name = config.get_param('cgs_autograph_integration.evidence_s3_bucket')
        return bucket_name

    def _validate_record(self):
        result = super(EvidenceEvent, self)._validate_record()
        return result and self._validate_model()

    def _validate_model(self):
        if self.record._name == "cgs.entity.evidence":
            return True
        else:
            raise ValueError(
                f"{self.name} can only be associated with evidence records.  Received {self.record._name}"
            )
