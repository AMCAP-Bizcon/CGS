from odoo import models, fields, api
import logging
from odoo.exceptions import ValidationError
from .cgs_routing_constants import DEFAULT_DELIVERY_METHOD, DEFAULT_DELIVERY_METHOD_INVOICE, SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE, INVOICES_ROUTING_TYPE

_logger = logging.getLogger(__name__)

# Combine SOP_ROUTING_TYPE and GOV_DOCS_ROUTING_TYPE as one valid string/entry for validation purposes
ALLOWED_ROUTING_TYPES = {f"{SOP_ROUTING_TYPE}/{GOV_DOCS_ROUTING_TYPE}".upper(), INVOICES_ROUTING_TYPE.upper()}


class DeliveryMethod(models.Model):
    _name = 'cgs.routing.delivery.method'
    _description = 'Method Of Delivery'

    name = fields.Char(string='Name', required=True)
    description = fields.Text(string='Description')
    active = fields.Boolean(string='Active', default=True)
    routing_type = fields.Char(string='Routing Type', required=True)

    @api.constrains('routing_type')
    def _check_routing_type(self):
        for record in self:
            if record.routing_type:
                normalized_type = record.routing_type.strip().upper()
                if normalized_type not in ALLOWED_ROUTING_TYPES:
                    raise ValidationError(
                        f"Invalid routing type '{record.routing_type}'. Allowed values are: {', '.join(sorted(ALLOWED_ROUTING_TYPES))}."
                    )

    @api.model
    def create(self, vals):
        val = vals.get('routing_type')
        if val is not None:
            if isinstance(val, str) and val.strip():
                val = val.strip().upper()
                vals['routing_type'] = val
            else:
                raise ValidationError("Routing Type is required and must be a non-empty string.")

        if 'name' in vals:
            normalized_name = vals['name'].strip()
            vals['name'] = normalized_name
            existing = self.with_context(active_test=False).search(
                [('name', '=ilike', vals['name'])], limit=1
            )
            if existing:
                if not existing.active:
                    vals['active'] = True
                existing.write(vals)
                return existing

        return super(DeliveryMethod, self).create(vals)

    # soft delete inorder to retain the values
    def unlink(self):
        self.action_deactivate()
        return

    def confirm_unlink(self):
        res = self.env.ref("cgs_rules_engine.action_cgs_delivery_method_delete").read()[0]
        res["res_id"] = self.id
        return res

    def action_deactivate(self):
        for record in self:
            if record.name.strip().upper() in (DEFAULT_DELIVERY_METHOD, DEFAULT_DELIVERY_METHOD_INVOICE):
                raise ValidationError(f"The delivery method '{record.name}' is the default method and cannot be deactivated.")
            if record.active:
                record.active = False
