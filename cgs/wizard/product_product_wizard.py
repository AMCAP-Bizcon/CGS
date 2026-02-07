import base64
import csv
import itertools
import logging
from odoo import models, fields
from odoo.exceptions import UserError
from odoo.addons.cgs.const import (
    CLIENT_PRICELIST_DISCOUNT_HELP_MSG,
    SERVICE_FEE_VALIDATION_MSG,
    COST_VALIDATION_MSG,
    DISCOUNT_VALIDATION_MSG,
    TAT_VALIDATION_MSG,
)

_logger = logging.getLogger(__name__)


class ProductProductWizard(models.Model):
    '''
    This exists to enable creating multiple product variants and their assoc.
    prices at once.
    '''
    _name = 'product.product.wizard'
    _description = 'Product Product Create Wizard'

    prod_tmpl_ids = fields.Many2many('product.template', string='Product Templates')
    jursdictions = fields.Many2many(
        'product.attribute.value',
        'jursidiction_attr_vals_rel',
        domain="[('attribute_id.name', '=', 'Jurisdiction')]"
    )
    entity_types = fields.Many2many(
        'product.attribute.value',
        'entity_type_attr_vals_rel',
        domain="[('attribute_id.name', '=', 'Entity Type')]"
    )
    filing_speeds = fields.Many2many(
        'product.attribute.value',
        'filing_speed_attr_vals_rel',
        domain="[('attribute_id.name', '=', 'Filing Speed')]"
    )
    tat = fields.Integer(string="TAT")
    cost = fields.Float()
    create_prices = fields.Boolean(default=False)
    service_fee = fields.Float()
    client_specific_pricelist_discount = fields.Float(help=CLIENT_PRICELIST_DISCOUNT_HELP_MSG, string='Client Discount')
    pricelist_id = fields.Many2one('product.pricelist')
    client_pricelist_ids = fields.Many2many('product.pricelist')
    create_type = fields.Selection([('all', 'All Variants Created'), ('partial', 'Specific Variants Created')],
                                   default='all', string="Creation Type", readonly=False, required=True, store=True)
    variant_file = fields.Binary(string='Variant File', store=True)
    allow_different_ptavs = fields.Boolean(default=False, string="Allow Product Templates with Differing Attribute Values")  # allow selecting product templates with differing ptavs
    create_missing_ptavs = fields.Boolean(default=False, string="Create Attribute Values on Product Template")  # whether to create ptavs when they don't already exist

    _sql_constraints = [
        (
            'check_service_fee_positive',
            'CHECK(service_fee >= 0)',
            SERVICE_FEE_VALIDATION_MSG
        ),
        (
            'check_cost_positive',
            'CHECK(cost >= 0)',
            COST_VALIDATION_MSG
        ),
        (
            'check_discount_positive',
            'CHECK(client_specific_pricelist_discount >= 0)',
            DISCOUNT_VALIDATION_MSG
        ),
        (
            'check_tat_positive',
            'CHECK(tat >= 0)',
            TAT_VALIDATION_MSG
        ),
    ]

    def create_variants(self):
        '''
        This is the main server action called by the wizard to create the variants/prices.
        '''
        if self.create_type == 'all':
            _logger.info('Creating all service variants')
            self._create_all_variants()
        elif self.create_type == 'partial':
            _logger.info(f'Creating partial variants using uploaded file')
            self._create_partial_variants()

    def _create_all_variants(self):
        variant_attribute_val_id_combos = self._get_attribute_value_combinations(
            self.jursdictions.ids,
            self.entity_types.ids,
            self.filing_speeds.ids
        )
        _logger.info(f'Creating {len(variant_attribute_val_id_combos)} service variants')
        self._create_variants_from_av_combinations(variant_attribute_val_id_combos)

    def _create_partial_variants(self):
        for rec in self:
            if rec.variant_file:
                data = base64.b64decode(rec.variant_file)
                data_string = data.decode('utf-8-sig')  # remove BOM if present

                variant_costs = {}
                variant_attribute_val_id_combos = []
                reader = csv.reader(data_string.splitlines(), quotechar='"', delimiter=',')
                headers = next(reader)

                # validate that all selected product templates have the same attributes and values
                prod_attrs = []
                last_prod_attr_ids = []
                last_prod_attr_line_value_ids = {}
                for prod_tmpl_id in self.prod_tmpl_ids:
                    prod_attrs = self._get_prod_tmpl_attributes(prod_tmpl_id.id)
                    if len(last_prod_attr_ids) > 0:  # skip the first time through the loop
                        # validate that all product templates have the same attributes
                        if last_prod_attr_ids != prod_attrs.mapped('id'):
                            _logger.error(f'Product templates do not have the same attributes: {last_prod_attr_ids} '
                                          f'does not match {prod_attrs}')
                            raise UserError('Products do not have the same attributes')

                        # validate that each attribute has the same values for all selected templates
                        # this prevents creating new values on the product attribute line, as happens in the create all variants function
                        if not self.allow_different_ptavs:
                            for last_line_attr_id in last_prod_attr_line_value_ids:
                                current_attr_line_value_ids = tuple(sorted(
                                    prod_attrs.filtered(lambda x: x.id == last_line_attr_id).attribute_line_ids.filtered(
                                        lambda y: y.product_tmpl_id == prod_tmpl_id).value_ids.ids))
                                if last_prod_attr_line_value_ids[last_line_attr_id] != current_attr_line_value_ids:
                                    attr_name = prod_attrs.filtered(lambda x: x.id == last_line_attr_id).name
                                    _logger.error(f'Product templates do not have the same attribute values for attribute '
                                                  f'{attr_name}: {last_prod_attr_line_value_ids[last_line_attr_id]} does '
                                                  f'not match {current_attr_line_value_ids}')
                                    raise UserError(f'Products do not have the same attribute values for attribute {attr_name}')

                    # save last loop values for comparison across product templates
                    for attr_id in prod_attrs.mapped('id'):
                        last_prod_attr_ids.append(attr_id)
                        last_line = prod_attrs.filtered(lambda x: x.id == attr_id).attribute_line_ids.filtered(
                            lambda y: y.product_tmpl_id == prod_tmpl_id)
                        last_prod_attr_line_value_ids[attr_id] = tuple(sorted(last_line.value_ids.ids))

                # validate that all attributes configured for the product template are provided
                headers_lower = [x.lower() for x in headers]
                prod_attrs_lower = [x.lower() for x in prod_attrs.mapped('name')]
                if not all(x in headers_lower for x in prod_attrs_lower):
                    _logger.error(f'Invalid attributes: {headers} provided for a product template that requires '
                                  f'{prod_attrs.mapped("name")}')
                    raise UserError(f'Invalid attributes: {headers} provided for a product template that requires '
                                    f'{prod_attrs.mapped("name")}')

                for row in reader:
                    variant_attribute_val_ids = []
                    variant_cost = None
                    for column_number, column_data in enumerate(row):
                        # if it's the cost column, add it to variant costs
                        if headers[column_number].lower() == 'cost':
                            variant_cost = column_data
                        # if the column is not an attribute for this product, ignore it
                        elif headers[column_number].lower() not in prod_attrs_lower:
                            continue
                        else:
                            # verify attribute value exists
                            attribute_id = self.env['product.attribute.value'].search(
                                [('attribute_id.name', '=ilike', headers[column_number]),
                                 ('name', '=ilike', row[column_number])]).id

                            if not attribute_id:
                                # can assume header is valid, since it's validated at the beginning, so value is invalid
                                _logger.error(f'Variant invalid: value {row[column_number]} '
                                              f'is invalid for attribute {headers[column_number]}')
                                raise UserError(f'Variant invalid: value {row[column_number]} '
                                                f'is invalid for attribute {headers[column_number]}')
                            else:
                                variant_attribute_val_ids.append(attribute_id)

                    # validate attribute values exist for all selected product templates, otherwise
                    # create_variants_from_av_combinations() creates ptavs for the product attribute lines
                    # where they are missing
                    if not self.create_missing_ptavs:
                        valid = True
                        for prod_tmpl_id in self.prod_tmpl_ids:
                            prod_attrs = self._get_prod_tmpl_attributes(prod_tmpl_id.id)
                            valid_ptav_ids = prod_attrs.attribute_line_ids.filtered(
                                lambda y: y.product_tmpl_id == prod_tmpl_id).value_ids.ids
                            if not all(x in valid_ptav_ids for x in variant_attribute_val_ids):
                                valid = False
                                break
                        if not valid:
                            invalid_value_names = prod_attrs.value_ids.filtered(lambda x: x.id in variant_attribute_val_ids).mapped('name')
                            _logger.error(f'Variant invalid: values {invalid_value_names} are not valid for for product template {prod_tmpl_id.name}')
                            raise UserError(f'Variant invalid: values {invalid_value_names} are not valid for for product template {prod_tmpl_id.name}')

                    if variant_cost:
                        variant_costs[tuple(variant_attribute_val_ids)] = float(variant_cost)

                    if variant_attribute_val_ids in variant_attribute_val_id_combos:
                        _logger.warning(f'Variant appears multiple times in the file: {row}')
                    else:
                        variant_attribute_val_id_combos.append(variant_attribute_val_ids)

                _logger.info(f'Creating {len(variant_attribute_val_id_combos)} variants')
                self._create_variants_from_av_combinations(variant_attribute_val_id_combos, variant_costs)
            else:
                raise UserError('Please upload a Variant File')

    def _create_variants_from_av_combinations(self, variant_attribute_val_id_combos, variant_costs=None):
        prod_tmpl_ids = self.prod_tmpl_ids.ids

        for prod_tmpl_id in prod_tmpl_ids:
            prod_tmpl = self._get_prod_tmpl(prod_tmpl_id)
            line_ids = prod_tmpl['valid_product_template_attribute_line_ids'].ids

            for variant_attribute_val_id_combo in variant_attribute_val_id_combos:
                # we want to make sure that a ptav value has been selected for each
                # product template attribute line; if there is a line for filing speeds for
                # product template, then the variants for that product need to have a filing speed.

                # validate number of attributes provided is at least as many as the product template requires
                if len(line_ids) > len(variant_attribute_val_id_combo):
                    _logger.error(f'Not enough attributes: {variant_attribute_val_id_combo} provided for a '
                                    f'product template that requires {len(line_ids)} attributes')
                    raise UserError(f'Not enough attributes: {len(variant_attribute_val_id_combo)} attributes provided '
                              f'for a product template that requires {len(line_ids)} attributes')

                # unsafe because this list may be incomplete
                ptav_ids_unsafe = self._get_prod_tmpl_attribute_val_ids(
                    prod_tmpl_id,
                    variant_attribute_val_id_combo
                )
                # safe because if the ptavs/attribute lines don't exist, we create them.
                ptav_ids_safe = self._handle_ptavs_and_ptals(
                    ptav_ids_unsafe,
                    prod_tmpl_id,
                    variant_attribute_val_id_combo
                )
                new_variant = self.env['product.product'].search([
                    ('product_tmpl_id', '=', prod_tmpl_id),
                    ('combination_indices', '=', ','.join(map(str, sorted(ptav_ids_safe)))),
                ])
                if not new_variant:
                    # variant doesn't exist, create it
                    variant_cost = variant_costs[tuple(variant_attribute_val_id_combo)] if variant_costs and tuple(
                        variant_attribute_val_id_combo) in variant_costs else None
                    new_variant = self._create_variant(prod_tmpl_id, ptav_ids_safe, variant_cost)
                    _logger.debug(f'Variant {variant_attribute_val_id_combo} does not exist, creating it'
                                  f'{"with cost " + str(variant_cost) if variant_cost else ""}')
                else:
                    # variant exists, update the cost
                    new_variant_values = {'tat': self.tat}
                    if variant_costs and tuple(variant_attribute_val_id_combo) in variant_costs:
                        # use variant-specific cost if provided
                        new_variant_values.update({
                            'standard_price': variant_costs[tuple(variant_attribute_val_id_combo)]
                        })
                        _logger.debug(f'Variant {variant_attribute_val_id_combo} exists, updating cost to '
                                      f'{variant_costs[tuple(variant_attribute_val_id_combo)]}')
                    elif new_variant['standard_price'] == 0.0:
                        # if variant cost is 0, set it to the cost value set on the wizard form
                        new_variant_values.update({
                            'standard_price': self.cost
                        })
                        _logger.debug(f'Variant {variant_attribute_val_id_combo} exists, updating cost to {self.cost}')
                    new_variant.write(new_variant_values)
                if new_variant is not False and self.create_prices:
                    self._create_pricelist_items(
                        new_variant['id'],
                        self.service_fee,
                        self.client_specific_pricelist_discount
                    )

    def _handle_ptavs_and_ptals(
            self,
            ptav_ids_unsafe,
            prod_tmpl_id,
            variant_attribute_val_id_combo
    ):
        ptav_ids_safe = []
        for idx, ptav_id in enumerate(ptav_ids_unsafe):
            if not ptav_id:
                # try to get the prod tmpl attr line, if there is not one, create it.
                attribute_val_id = variant_attribute_val_id_combo[idx]
                attribute_id = self._get_attribute_id(
                    attribute_val_id
                )
                attribute_line_id = self._get_attribute_line_id(
                    prod_tmpl_id,
                    attribute_id
                )
                if not attribute_line_id:
                    attribute_line_id = self._create_attribute_line(
                        prod_tmpl_id,
                        attribute_id,
                        attribute_val_id
                    )
                    # ptav gets created automatically when we
                    # create the attribute line id.
                    ptav_id = self._get_ptav_id(attribute_line_id, attribute_val_id)
                else:
                    # updating the product template attribute
                    # line with a new attribute value automatically
                    # creates the necessary ptav.
                    self._update_attribute_line_attribute_vals(
                        attribute_line_id,
                        attribute_val_id
                    )
                    ptav_id = self._get_ptav_id(
                        attribute_line_id,
                        attribute_val_id
                    )
            ptav_ids_safe.append(ptav_id)
        return ptav_ids_safe

    ###############################################
    # These helpers follow the CRUD pattern below #
    ###############################################
    def _create_variant(self, prod_tmpl_id, ptav_ids, variant_cost=None):
        try:
            variant_cost = self.cost if variant_cost is None else variant_cost
            new_variant = self.env['product.product'].create({
                'product_tmpl_id': prod_tmpl_id,
                'product_template_attribute_value_ids': ptav_ids,
                'standard_price': variant_cost,
                'tat': self.tat,
            })
            return new_variant
        except Exception as unique_err:
            print(unique_err)
            return False

    def _create_pricelist_item(
            self,
            pricelist_id,
            variant_id,
            fee
    ):
        self.env['product.pricelist.item'].create({
            'pricelist_id': pricelist_id,
            'product_id': variant_id,
            'base': 'standard_price',
            'price_surcharge': fee,
            'compute_price': 'formula',
            'applied_on': '0_product_variant'
        })

    def _create_client_specific_pricelist_item(
            self,
            pricelist_id,
            base_pricelist_id,
            variant_id,
            discount
    ):
        self.env['product.pricelist.item'].create({
            'pricelist_id': pricelist_id,
            'product_id': variant_id,
            'base': 'pricelist',
            'base_pricelist_id': base_pricelist_id,
            'price_surcharge': -1 * discount,
            'compute_price': 'formula',
            'applied_on': '0_product_variant'
        })

    def _create_pricelist_items(
            self,
            variant_id,
            service_fee,
            client_specific_discount
    ):
        self._create_pricelist_item(
            self.pricelist_id.id,
            variant_id,
            service_fee
        )
        for pricelist_id in self.client_pricelist_ids:
            self._create_client_specific_pricelist_item(
                pricelist_id.id,
                self.pricelist_id.id,
                variant_id,
                client_specific_discount
            )

    def _create_attribute_line(
            self,
            prod_tmpl_id,
            attribute_id,
            attribute_val_id,
    ):
        return self.env['product.template.attribute.line'].create({
            'attribute_id': attribute_id,
            'product_tmpl_id': prod_tmpl_id,
            'value_ids': [attribute_val_id]
        })['id']

    def _get_product_variant(self, ptav_ids):
        variant = self.env['product.product'].search([
            ('combination_indices', '=', ','.join(map(str, sorted(ptav_ids)))),
        ])
        return variant

    def _get_ptav_id(self, attribute_line_id, attribute_val_id):
        ptav = self.env['product.template.attribute.value'].search([
            ('attribute_line_id', '=', attribute_line_id),
            ('product_attribute_value_id', '=', attribute_val_id)
        ])
        return ptav.id

    def _get_prod_tmpl(self, prod_tmpl_id):
        product_template = self.env['product.template'].browse([
            prod_tmpl_id
        ])
        return product_template

    def _get_attribute_line_id(self, prod_tmpl_id, attribute_id):
        attribute_line = self.env['product.template.attribute.line'].search([
            ('product_tmpl_id', '=', prod_tmpl_id),
            ('attribute_id', '=', attribute_id)
        ])
        return attribute_line.id

    def _get_attribute_id(self, attribute_val_id):
        attribute_val = self.env['product.attribute.value'].search_read([
            ('id', '=', attribute_val_id)
        ])
        return attribute_val[0]['attribute_id'][0]

    def _get_prod_tmpl_attribute_val_ids(self, prod_tmpl_id, attr_val_ids):
        ptav_ids = []
        for attr_val_id in attr_val_ids:
            ptav_id = self.env['product.template.attribute.value'].search([
                ('product_tmpl_id', '=', prod_tmpl_id),
                ('product_attribute_value_id', '=', attr_val_id)
            ])
            ptav_ids.append(ptav_id.id)
        return ptav_ids

    def _get_prod_tmpl_attributes(self, prod_tmpl_id):
        ptas = self.env['product.template.attribute.line'].search([
            ('product_tmpl_id', '=', prod_tmpl_id)
        ]).attribute_id
        return ptas

    def _get_attribute_value_combinations(
            self,
            jurisdiction_attribute_val_ids=None,
            entity_type_attribute_val_ids=None,
            filing_speed_attribute_val_ids=None
    ):
        attr_val_id_list_of_lists = []
        if jurisdiction_attribute_val_ids:
            attr_val_id_list_of_lists.append(list(jurisdiction_attribute_val_ids))
        if entity_type_attribute_val_ids:
            attr_val_id_list_of_lists.append(list(entity_type_attribute_val_ids))
        if filing_speed_attribute_val_ids:
            attr_val_id_list_of_lists.append(list(filing_speed_attribute_val_ids))

        return list(itertools.product(*attr_val_id_list_of_lists))

    def _update_attribute_line_attribute_vals(
            self,
            attribute_line_id,
            attribute_val_id
    ):
        attribute_line = self.env['product.template.attribute.line'].browse([
            attribute_line_id
        ])
        attribute_val_ids = attribute_line['value_ids'].ids
        if attribute_val_id not in attribute_val_ids:
            attribute_val_ids.append(attribute_val_id)
            attribute_line.write({
                'value_ids': attribute_val_ids
            })
