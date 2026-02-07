from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CgsFulfillmentBoat(models.Model):
    ''' Fulfillment model for data specific to boat registrations.
        See CgsFulfillmentWorkflow for more information about the fulfillment module data model.
    '''

    _inherit = ['cgs.fulfillment.base', 'mail.activity.mixin', 'mail.thread']
    _name = 'cgs.fulfillment.boat'
    _description = 'Boat specific fulfillment model'

    boat_id = fields.Many2one(related='order_line_id.boat_id')

    vessel_name = fields.Char(related='boat_id.name', readonly=False)

    dl_number = fields.Char(related='boat_id.dl_number', readonly=False)
    duration = fields.Selection(related='boat_id.duration', readonly=False)
    length = fields.Selection(related='boat_id.length', readonly=False)
    boat_filing_date = fields.Date(related='boat_id.filing_date', readonly=False)
    expiration_date = fields.Date(related='boat_id.expiration_date', readonly=False)

    @api.constrains('status')
    def _validate_fulfillment(self):
        for fulfillment in self:
            if fulfillment.status in ['ready_for_delivery', 'complete']:

                if not fulfillment.boat_filing_date or not fulfillment.expiration_date:
                    raise ValidationError(
                        'Please ensure all boat registrations have a valid filing date and expiration date.')


    # Taking reference from other fulfillment units will change payload as per boat items for autograf
    # This will need to be refactored in base as logic is repeated
    def _get_order_data(self, fulfillment, request_data):
        request_data['details'] = fulfillment._get_order_line_data()
        request_data['ancillaryJurisdictionData'] = []
        entity_unit_id = self.parent_id.entity_id._get_domestic_unit()
        # Populate entity data
        request_data['entity'] = fulfillment.entity_id._get_entity_json(request_data, entity_unit_id)
        return request_data
