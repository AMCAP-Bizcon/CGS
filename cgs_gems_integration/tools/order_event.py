from odoo import fields
from .events import OrderBasedEvent


class OrderEvent(OrderBasedEvent):
    name = "OrderEvent"

    def _get_event_data(self):
        """

        :return: dictionary of data associated with sale order event
        """
        order = self.record
        domestic_unit_id =  order.entity_id._get_domestic_unit()
        shipping_tag = self.env.ref('cgs.gems_shipping', raise_if_not_found=False)
        shipping_products = order.order_line.filtered(
            lambda line: shipping_tag.id in line.product_template_id.tag_ids.ids
        )
        total_shipping_cost = sum(shipping_products.mapped('price_total')) if shipping_products else 0
        data = {
            "data_api_type": "ORDER",
            "gems_account_id": order.entity_id.account_id.gems_account_id,
            "gems_entity_id": order.entity_id.gems_entity_id,
            "galaxy_entity_id": order.entity_id.id,
            "galaxy_unit_id": domestic_unit_id.id if domestic_unit_id else None,
            "galaxy_account_id": order.entity_id.account_id.id,
            "record_id": order.name,
            "order_number": order.name,
            "entity_name": order.entity_id.name,
            "date_created": fields.Datetime.to_string(order.create_date),
            "service_details": [
                {
                    "name": line.product_template_id.name,
                    "external_product_id": line.product_template_id.get_external_id().get(line.product_template_id.id),
                    "quantity": int(line.product_uom_qty or 0),
                    "fee": line.service_fee,
                    "cost": line.base_cost,
                    "discount": line.discount,
                    "total": line.price_total,
                    "unit_price": line.price_unit,
                    "is_expedited": line._is_expedited(),
                    "jurisdiction": line.fulfillment_workflow_id.entity_unit_id.jurisdiction_id.get_formatted_code() if line.fulfillment_workflow_id.entity_unit_id else None,
                    "filing_speed": line.filing_speed_id.name or None,
                    "fulfillment_status": line.fulfillment_workflow_id.get_field_visible_name('status'),
                    "completion_date": (
                        fields.Date.to_string(line.fulfillment_status_updated_timestamp)
                        if line.fulfillment_status_updated_timestamp
                        else None
                    ),
                    "expedited_cost": line.expedite_cost,
                    "coa_filing_date": fields.Date.to_string(line.fulfillment_workflow_id.coa_filing_date) if line.product_template_id._is_coa()
                                                                                                                  and line.fulfillment_workflow_id.coa_filing_date else None,
                }
                for line in order.order_line.filtered(lambda el: el.display_type !='line_section'
                                                                 and shipping_tag.id not in el.product_template_id.tag_ids.ids)
            ],
            "shipping_total": total_shipping_cost,
            "gems_order_number": order.gems_order_id or None,
            "entity_type": order.entity_id.entity_type,
            "record_model": "sale.order",
            "legacy_id": order.legacy_id or None,
        }
        return data


    def _validate_record(self):
        if self.record._name == "sale.order":
            return True
        else:
            raise ValueError(
                f"{self.name} can only be associated with Sale Order records.  Received {self.record._name}"
            )
