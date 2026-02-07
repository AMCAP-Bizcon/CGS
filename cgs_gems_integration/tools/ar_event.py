from odoo import fields
from .events import ARBasedEvent
import logging

_logger = logging.getLogger(__name__)

class AREvent(ARBasedEvent):
    name = "AREvent"

    def _get_event_data(self):
        """
        https://corpcreations.atlassian.net/wiki/spaces/GATG/pages/2510422032/AR
        :param: self
        :return: dictionary of data associated with AR event
        """
        fulfillment = self.record
        unit_id = fulfillment.entity_unit_id
        client_order_ref = fulfillment.order_id.client_order_ref
        ar_refs = ""
        if client_order_ref:
            ar_refs = ",".join(
                ref.strip()
                for ref in client_order_ref.split(",")
                if ref.strip().lower().startswith("ar-")
            )

        if not ar_refs and fulfillment.order_id.legacy_id:
            _logger.warning(f"Unable to send AR GEMS Event because customer reference don't have AR- invoice ids for order - {fulfillment.order_id.name} legacy - {fulfillment.order_id.legacy_id}")
            return False

        data = {
            "data_api_type": "AR",
            "gems_entity_id": fulfillment.entity_id.gems_entity_id,
            "gems_account_id": fulfillment.account_id.gems_account_id,
            "galaxy_entity_id": fulfillment.entity_id.id,
            "galaxy_unit_id": unit_id.id if unit_id else None,
            "galaxy_account_id": fulfillment.account_id.id,
            "legacy_id": ar_refs,
            "agent": unit_id.get_agent_name() if unit_id else None,
            "date_filed":  (
                fields.Date.to_string(fulfillment.date_filed)
                if fulfillment.date_filed
                else None
            ),
            "date_to_state": (
                fields.Date.to_string(fulfillment.date_sent_to_state)
                if fulfillment.date_sent_to_state
                else None
            ),
            "filing_due_date": (
                fields.Date.to_string(unit_id.next_filing_date)
                if unit_id and unit_id.next_filing_date
                else None
            ),
            "registration_date": (
                fields.Date.to_string(unit_id.registration_date)
                if unit_id and unit_id.registration_date
                else None
            ),
            "date_to_client": (
                fields.Date.to_string(fulfillment.date_sent_to_client)
                if fulfillment.date_sent_to_client
                else None
            ),
            "record_id": fulfillment.id,
            "state_file_number": unit_id.state_file_number if unit_id else None,
            "jurisdiction": unit_id.jurisdiction_id.get_formatted_code() if unit_id else None,
            "state_cost": fulfillment.order_line_id.base_cost,
            "fulfilment_status": fulfillment.get_field_visible_name('status'),
            "filing_confirmation_number": fulfillment.confirmation_number or None,
            "subscription_id": fulfillment.order_line_id.id,
            "fulfillment_id": fulfillment.id,
            "record_model": "cgs.fulfillment.workflow",
        }
        if fulfillment.status == "action_required":
            reason = fulfillment.action_required_reason_id.name if fulfillment.action_required_reason_id else ""
            data.update({"action_required_reason": reason})
        return data

    def _validate_record(self):
        if self.record._name == "cgs.fulfillment.workflow":
            return True
        else:
            raise ValueError(
                f"EntityCreationEvent can only be associated with fulfillment workflow records.  Received {self.record._name}"
            )
