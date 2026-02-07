from odoo import fields
from .events import AuditBasedEvent


class AuditEvent(AuditBasedEvent):
    name = "AuditEvent"

    def _get_event_data(self):
        """
        https://corpcreations.atlassian.net/wiki/spaces/GATG/pages/2510422032/AR
        :param: self
        :return: dictionary of data associated with Audit event
        """
        fulfillment = self.record
        data = {
            "data_api_type": "COA_AUDIT_RESULTS",
            "gems_entity_id": fulfillment.entity_id.gems_entity_id,
            "gems_account_id": fulfillment.account_id.gems_account_id,
            "galaxy_entity_id": fulfillment.entity_id.id,
            "galaxy_unit_id": fulfillment.entity_unit_id.id,
            "galaxy_account_id": fulfillment.account_id.id,
            "galaxy_order_number": fulfillment.order_id.name,
            "record_id": fulfillment.id,
            "entity_name": fulfillment.entity_id.name,
            "entity_type": fulfillment.entity_id.entity_type,
            "jurisdiction": fulfillment.entity_unit_id.jurisdiction_id.get_formatted_code(),
            "registration_date": (
                fields.Date.to_string(fulfillment.entity_unit_id.registration_date)
                if fulfillment.entity_unit_id.registration_date
                else None
            ),
            "audit_result": fulfillment.get_field_visible_name('audit_status') or None,
            "notes": fulfillment.audit_notes or None,
            "is_domestic": (fulfillment.entity_unit_id.filing_type == 'domestic'),
            "has_ar_service": fulfillment.ar_choice or fulfillment.entity_id._has_ar_subscription(jurisdiction=fulfillment.entity_unit_id.jurisdiction_id),
            "agent": fulfillment.get_agent_name(),
            "record_model": "cgs.fulfillment.audit",
        }
        return data

    def _validate_record(self):
        if self.record._name == "cgs.fulfillment.audit":
            return True
        else:
            raise ValueError(
                f"{self.name} can only be associated with fulfillment audit records.  Received {self.record._name}"
            )
