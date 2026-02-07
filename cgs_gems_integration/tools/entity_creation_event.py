from odoo import fields
from .events import EntityCreationBasedEvent
from odoo.addons.cgs.const import PRODUCT_ID_FORMATION


class EntityCreationEvent(EntityCreationBasedEvent):
    name = "EntityCreationEvent"

    def _get_event_data(self):
        """
        https://corpcreations.atlassian.net/wiki/spaces/GATG/pages/2545123341/Entity+Creation
        :param: self
        :return: dictionary of data associated with entity creation event
        """
        if self.record._name == "cgs.fulfillment.workflow":
            unit_id = self.record.entity_id._get_domestic_unit()
            formation_fulfillment = self.record.entity_id.order_ids.order_line.fulfillment_workflow_id.filtered(
                lambda workflow: workflow.product_template_id.id in [self.env.ref(PRODUCT_ID_FORMATION).id]
                            and workflow.status == 'complete')

            data = {
                "data_api_type": "NEW_ENTITY",
                "is_domestic": "true",
                "record_id": self.record.entity_id.id,
                "record_model": 'cgs.entity',
                # For entity creation this value should always be 0
                "gems_entity_id": 0,
                "gems_account_id": self.record.entity_id.account_id.gems_account_id,
                "galaxy_entity_id": self.record.entity_id.id,
                "galaxy_unit_id": unit_id.id if unit_id else None,
                "galaxy_account_id": self.record.entity_id.account_id.id,
                "entity_name": self.record.entity_id.name,
                "entity_type": self.record.entity_id.entity_type,
                "jurisdiction": unit_id.jurisdiction_id.get_formatted_code() if unit_id else None,
                "state_file_number": unit_id.state_file_number if unit_id else None,
                "registration_date": fields.Date.to_string(unit_id.registration_date) if unit_id else None,
                # For entity create events, we use the formation date
                "agent_effective_from": (
                    fields.Date.to_string(self.record.coa_filing_date)
                    if self.record.coa_filing_date
                    else None
                ),
                "has_ar_service": self.record.entity_id._has_ar_subscription(),
                "agent":  unit_id.get_agent_name() if unit_id else None,
                "fincen_id": (formation_fulfillment[0].filer_id.fincen_id or "") if len(formation_fulfillment) else ""
            }
            return data
        #TODO: Handle it for cgs.fulfillment.unit

    def _validate_record(self):
        if self.record._name == "cgs.fulfillment.workflow":
            return True
        else:
            raise ValueError(
                f"EntityCreationEvent can only be associated with fulfillment workflow records.  Received {self.record._name}"
            )
