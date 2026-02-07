from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CgsFulfillmentDba(models.Model):
    ''' Fulfillment model for data specific to dba related filings.
        See CgsFulfillmentWorkflow for more information about the fulfillment module data model.
    '''

    _inherit = ['cgs.fulfillment.base', 'mail.activity.mixin', 'mail.thread']
    _name = 'cgs.fulfillment.dba'
    _description = 'DBA specific fulfillment model'

    # dba_ids = fields.One2many('cgs.entity.dba', compute='_compute_dba_ids', inverse='_set_dbas', readonly=False)

    dba_id = fields.Many2one(related='order_line_id.dba_id')

    dba_name = fields.Char(related='dba_id.name', readonly=False)

    authority = fields.Char(related='dba_id.authority')

    authority_char = fields.Char(related='dba_id.authority_char', readonly=False)

    authority_county = fields.Selection(related='dba_id.authority_county', readonly=False)

    authority_type = fields.Selection(related='dba_id.authority_type', readonly=False)

    is_county_only = fields.Boolean(related='dba_id.is_county_only')

    dba_posted_date = fields.Date(related='dba_id.posted_date', readonly=False)

    expiration_date = fields.Date(related='dba_id.expiration_date', readonly=False)

    no_expiration = fields.Boolean(related='dba_id.no_expiration', readonly=False)

    dba_rule_id = fields.Many2one('cgs.dba.rules', compute='_compute_dba_rules', store=False)
    dba_jurisdiction_id = fields.Many2one(related='dba_rule_id.jurisdiction_id', readonly=True, store=False)
    dba_signature_requirement = fields.Selection(related='dba_rule_id.signature_requirement', readonly=True,
                                                 store=False)
    dba_term = fields.Selection(related='dba_rule_id.term', readonly=True, store=False)
    dba_filing_type = fields.Selection(related='dba_rule_id.filing_type', readonly=True, store=False)
    dba_original_signature = fields.Boolean(related='dba_rule_id.original_signature', readonly=True, store=False)
    dba_address_requirement = fields.Selection(related='dba_rule_id.address_requirement', readonly=True, store=False)
    dba_name_availability = fields.Selection(related='dba_rule_id.name_availability', readonly=True, store=False)
    dba_notes = fields.Text(related='dba_rule_id.notes', readonly=True, store=False)

    dba_pa_address = fields.Char(string='DBA Principal Address', compute="compute_dba_pa_info")
    dba_ma_address = fields.Char(string='DBA Mailing Address', compute="compute_dba_ma_info")
    is_dba_cancellation = fields.Boolean(string="Is DBA Cancellation", compute="_compute_is_dba_cancellation")

    @api.depends('dba_id.pa_address.display_name')
    def compute_dba_pa_info(self):
        for record in self:
            record.dba_pa_address = False

            if record.dba_id and record.dba_id.pa_address:
                record.dba_pa_address = record.dba_id.pa_address.display_name

    @api.depends('dba_id.ma_address.display_name')
    def compute_dba_ma_info(self):
        for record in self:
            record.dba_ma_address = False

            if record.dba_id and record.dba_id.ma_address:
                record.dba_ma_address = record.dba_id.ma_address.display_name

    @api.depends('jurisdiction_ptav_id')
    def _compute_dba_rules(self):
        for rec in self:
            jurisdiction = rec.jurisdiction_ptav_id
            if jurisdiction:
                rule = self.env['cgs.dba.rules'].search([
                    ('jurisdiction_id', '=', jurisdiction.name.split('-')[0].strip())
                ], limit=1)
                rec.dba_rule_id = rule
            else:
                rec.dba_rule_id = False

    @api.depends("parent_id.product_template_id")
    def _compute_is_dba_cancellation(self):
        dba_cancel_template = self.env.ref("cgs.product_template_dba_cancellation", raise_if_not_found=False)       
        for rec in self:
            rec.is_dba_cancellation = (
                bool(dba_cancel_template)
                and rec.parent_id.product_template_id.id == dba_cancel_template.id
            )

    @api.onchange('no_expiration')
    def _on_change_jurisdiction(self):
        for fulfillment in self:
            fulfillment.expiration_date = None


    # @api.depends('entity_id.dba_ids')
    # def _compute_dba_ids(self):
    #     for fulfillment_dba in self:
    #         dba_ids = []
    #         for entity_dba in fulfillment_dba.entity_id.dba_ids:
    #             if entity_dba.jurisdiction_id == fulfillment_dba.jurisdiction_id:
    #                 dba_ids.append(entity_dba.id)
    #         fulfillment_dba.dba_ids = dba_ids
    #
    # def _set_dbas(self):
    #     for fulfillment_dba in self:
    #         new_dbas = fulfillment_dba.dba_ids - fulfillment_dba.entity_id.dba_ids
    #         for dba in new_dbas:
    #             self.env['cgs.entity.dba'].create({
    #                 'entity_id': dba.entity_id.id,
    #                 'name': dba.name,
    #                 'jurisdiction_id': dba.jurisdiction_id.id,
    #                 'authority_type': dba.authority_type,
    #                 'authority': dba.authority,
    #                 'filing_date': dba.filing_date,
    #                 'expiration_date': dba.expiration_date,
    #             })
    #
    #


    # Taking reference from other fulfillment units will change payload as per dba items for autograf
    # This will need to be refactored in base as logic is repeated
    def _get_order_data(self, fulfillment, request_data):
        request_data['details'] = fulfillment._get_order_line_data()
        request_data['ancillaryJurisdictionData'] = []
        entity_unit_id = self.parent_id.entity_id._get_domestic_unit()
        # Populate entity data
        request_data['entity'] = fulfillment.entity_id._get_entity_json(request_data, entity_unit_id)
        return request_data
