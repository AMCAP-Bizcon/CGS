from odoo import fields, models, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import ORDER_LINE_MAX_QTY, PRODUCT_NAME_CERTIFIED_COPY, PRODUCT_NAME_GOOD_STANDING, \
    PRODUCT_NAME_APOSTILLE, PRODUCT_NAME_GOOD_STANDING_LONG_FORM, PRODUCT_NAME_NOTARIZED_AFFIDAVIT, \
    PRODUCT_NAME_REGULAR_COPY, PRODUCT_NAME_CERTIFICATE_OF_FACT, PRODUCT_NAME_CERTIFICATE_OF_INCUMBENCY, \
    PRODUCT_NAME_NAME_RESERVATION, PRODUCT_NAME_RESTATED_FORWARD, PRODUCT_NAME_REGULAR_COPY_HISTORY, \
    PRODUCT_NAME_CERTIFIED_HISTORY


class CgsOrderWizardBoat(models.TransientModel):
    _name = 'cgs.order.wizard.document'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Document Retrieval'

    qty_gsc = fields.Integer(default=0, string=PRODUCT_NAME_GOOD_STANDING)
    qty_gsc_long = fields.Integer(default=0, string=PRODUCT_NAME_GOOD_STANDING_LONG_FORM)
    qty_cc = fields.Integer(default=0, string=PRODUCT_NAME_CERTIFIED_COPY)
    qty_apostille = fields.Integer(default=0, string=PRODUCT_NAME_APOSTILLE)
    qty_notarized_affidavit = fields.Integer(default=0, string=PRODUCT_NAME_NOTARIZED_AFFIDAVIT)
    qty_regular_copy = fields.Integer(default=0, string=PRODUCT_NAME_REGULAR_COPY)
    qty_certificate_of_fact = fields.Integer(default=0, string=PRODUCT_NAME_CERTIFICATE_OF_FACT)
    qty_certificate_of_incumbency = fields.Integer(default=0, string=PRODUCT_NAME_CERTIFICATE_OF_INCUMBENCY)
    qty_name_reservation = fields.Integer(default=0, string=PRODUCT_NAME_NAME_RESERVATION)
    qty_restated_forward = fields.Integer(default=0, string=PRODUCT_NAME_RESTATED_FORWARD)
    qty_regular_history = fields.Integer(default=0, string=PRODUCT_NAME_REGULAR_COPY_HISTORY)
    qty_certified_history = fields.Integer(default=0, string=PRODUCT_NAME_CERTIFIED_HISTORY)

    state = fields.Selection(default='document_retrieval')

    # Since we don't want to have the user specify distinct jurisdictions for each service, we will choose CC as
    # the product by which we filter the jurisdiction attribute list, when we apply the attribute value to each
    # product type, the appropriate variant will still be selected
    jurisdiction_attribute_ids = fields.Many2many(comodel_name='product.template.attribute.value',
                                                  relation='cgs_order_wizard_document_jurisdiction_ptav_rel',
                                                  domain=[('attribute_id.name', '=', 'Jurisdiction'),
                                                          ('product_tmpl_id.name', '=', PRODUCT_NAME_CERTIFIED_COPY)])

    # Currently certified copy is the only document retrieval service that has filing speeds defined
    filing_speed_ptav_id = fields.Many2one(comodel_name='product.template.attribute.value',
                                           relation='cgs_order_wizard_document_speed_ptav_rel',
                                           string='Filing Speed',
                                           domain=[('attribute_id.name', '=', 'Filing Speed'),
                                                   ('product_tmpl_id.name', '=', PRODUCT_NAME_CERTIFIED_COPY)])

    def _check_and_add(self, order_id, product_name, qty, entity_id=None, jurisdiction=None, filing_speed=None):
        if qty > 0:
            order_id._create_order_line(product_name, entity_id, jurisdiction, filing_speed=filing_speed, quantity=qty)

    def _create_order_lines(self, order_id, entity_id):

        # add jurisdiction specific line items, they will grouped once order is created, since the attribute
        # combinations are different amongst products, we'll explicitly add lines rather than iterate of all qyt fields
        for jurisdiction in self.jurisdiction_attribute_ids:
            self._check_and_add(order_id, self._fields['qty_gsc'].string, self.qty_gsc, entity_id, jurisdiction)

            self._check_and_add(order_id, self._fields['qty_gsc_long'].string, self.qty_gsc_long,
                                jurisdiction=jurisdiction)

            self._check_and_add(order_id, self._fields['qty_cc'].string, self.qty_cc, entity_id, jurisdiction,
                                self.filing_speed_ptav_id)

            self._check_and_add(order_id, self._fields['qty_apostille'].string, self.qty_apostille, entity_id,
                                jurisdiction)

            self._check_and_add(order_id, self._fields['qty_notarized_affidavit'].string, self.qty_notarized_affidavit,
                                entity_id, jurisdiction)

            self._check_and_add(order_id, self._fields['qty_regular_copy'].string, self.qty_regular_copy, entity_id,
                                jurisdiction)

            self._check_and_add(order_id, self._fields['qty_certificate_of_fact'].string, self.qty_certificate_of_fact,
                                entity_id, jurisdiction)

            self._check_and_add(order_id, self._fields['qty_certificate_of_incumbency'].string,
                                self.qty_certificate_of_incumbency, entity_id, jurisdiction)

            self._check_and_add(order_id, self._fields['qty_name_reservation'].string, self.qty_name_reservation,
                                entity_id, jurisdiction)

            self._check_and_add(order_id, self._fields['qty_restated_forward'].string, self.qty_restated_forward,
                                jurisdiction=jurisdiction)

            self._check_and_add(order_id, self._fields['qty_certified_history'].string, self.qty_certified_history,
                                jurisdiction=jurisdiction)

        # add line items that do not have jurisdiction attributes
        self._check_and_add(order_id, self._fields['qty_regular_history'].string, self.qty_regular_history)

    @api.constrains('jurisdiction_attribute_ids')
    def _constrains_entities(self):
        if len(self.jurisdiction_attribute_ids) < 1:
            raise ValidationError('Please select at least one jurisdiction.')
        total = 0
        for key in self.fields_get():
            if key.startswith('qty'):
                value = self[key]
                if value > ORDER_LINE_MAX_QTY:
                    raise ValidationError('Please limit quantities to ' + str(ORDER_LINE_MAX_QTY))
                total += value
        if total < 1:
            raise ValidationError('Please select at least one document retrieval service.')

    def action_next(self):
        return self.wizard_id._navigate_summary()

    def action_previous(self):
        return self.wizard_id._navigate_configuration()
