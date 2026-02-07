from odoo import models, fields, api
import logging
from .cgs_routing_constants import CONDITION_PARAMETERS, ROUTING_TYPES

_logger = logging.getLogger(__name__)

class CgsRoutingConditionsFields(models.Model):
    _name = 'cgs.routing.fields.mapping'
    _description = 'Mapping between Condition Parameters and Routing Types'
    _rec_name = 'conditions_parameter'

    conditions_parameter = fields.Selection(CONDITION_PARAMETERS, required=True)
    routing_type = fields.Selection(ROUTING_TYPES, required=True)

    def name_get(self):
        """
        Customize the display name for Many2one dropdowns.
        """
        result = []
        for record in self:
            condition_label = f"{dict(CONDITION_PARAMETERS).get(record.conditions_parameter, '')}"
            result.append((record.id, f"{condition_label}"))
        return result
