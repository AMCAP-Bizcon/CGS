import json

from odoo import fields
from odoo.addons.cgs_gems_integration.const import ENTITY_API_STATUS_ENABLED_FOR_GEMS_SYNC


class BaseEvent:
    """Abstract class for Events, it should be inherited for concrete events.

    `should_be_sent` and `_get_event_data` need to be overridden.
    """
    name: str = NotImplemented  # needs to be override in subclass

    def __init__(self, record, *args, **kwargs):
        self._data = None
        self.record = record
        self.env = record.env
        self.context = record.env.context
        self.args = args
        for k, v in kwargs.items():
            setattr(self, k, v)

    def __str__(self, *args, **kwargs):
        return str(self.data)

    def __repr__(self, *args, **kwargs):
        return repr(self.data)

    def _validate_record(self):
        """
        Validates a record and determines its validity.

        This method implements a custom validation logic for a record.
        If the record is not valid for the event, it should raise a ValueError
        with an appropriate message explaining why the record is invalid.

        Returns:
            bool: True if the record is valid.

        Raises:
            ValueError: If the record is not valid for this event.
        """

        is_valid = False
        gems_account_id = self.data.get("gems_account_id")
        if gems_account_id and gems_account_id > 0:
            # gems_account_id is required for all messages
            is_valid = True
        else:
            raise ValueError(
                f"Invalid gems_account_id {gems_account_id}.  Event for GEMS integration must contain a "
                f"valid gems_account_id in message payload."
            )

        return is_valid

    @property
    def data(self):
        if self._data is None:
            self._data = self._get_event_data() if self.record else {}
        return self._data

    @property
    def account(self):
        raise NotImplementedError()

    def to_json(self):
        self.data.update({"date_published": fields.Datetime.to_string(fields.Datetime.now())})
        return json.dumps(self.data)

    def should_be_sent(self):
        """Current implementation return True if both account and entity associated with the event have gems enabled flags true"""
        return self.env["ir.config_parameter"].sudo().get_param("cgs_gems_integration.enabled") == 'True' \
               and self.account.is_gems_enabled

    def order_should_be_sent(self, order_id):
        return (self.record.entity_id.is_gems_enabled
                 and self.record.entity_id.gems_entity_id
                 and order_id.state in ['sale', 'done', 'cancel']
                 and order_id.order_line.fulfillment_workflow_id)


class EntityCreationBasedEvent(BaseEvent):
    @property
    def account(self):
        return self.record.order_id.ordered_for_id

    def should_be_sent(self):
        return (
                super().should_be_sent()
                and self.record.entity_id.is_gems_enabled
                and not self.record.entity_id.gems_entity_id
                and self.record.entity_id.gems_entity_api_status == ENTITY_API_STATUS_ENABLED_FOR_GEMS_SYNC[0]
                and self._validate_record()
        )


class EntityBasedEvent(BaseEvent):

    @property
    def account(self):
        return self.record.account_id

    def should_be_sent(self):
        """Current implementation return True if both account and entity associated with the event have gems enabled flags true"""
        return (
                super().should_be_sent()
                and self.record.entity_id.is_gems_enabled
                and self.record.entity_id.gems_entity_id
                and self._validate_record()
        )


class OrderBasedEvent(BaseEvent):
    """Events that receive a Sale Order as Record."""

    @property
    def account(self):
        return self.record.ordered_for_id

    def should_be_sent(self):
        return (
                super().should_be_sent()
                and self.order_should_be_sent(self.record)
                and self._validate_record()
        )


class FulfillmentBasedEvent(BaseEvent):
    """Events that receive a Fulfillment Line as Record."""

    @property
    def account(self):
        return self.record.order_id.ordered_for_id

    def should_be_sent(self):
        return (
                super().should_be_sent()
                and self.order_should_be_sent(self.record.order_id)
                and self._validate_record()
        )


class ARBasedEvent(FulfillmentBasedEvent):
    """Events that receive a AR line as Record."""

    def should_be_sent(self):
        return (
                super().should_be_sent()
                and self.record.product_template_id.is_gems_ar
        )

class AuditBasedEvent(BaseEvent):
    """Events that receive a Audit Fulfillment Line as Record."""

    @property
    def account(self):
        return self.record.account_id

    def should_be_sent(self):
        return (
            super().should_be_sent()
            and self.record.entity_id
            and self.record.entity_id.gems_entity_id
            and self.record.audit_workflow_status == "40_complete"
            and self._validate_record()
        )
