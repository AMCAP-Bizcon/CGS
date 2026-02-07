import logging

from odoo import models, fields, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class PricelistRulesDuplicationWizard(models.TransientModel):
    _name = 'pricelist.rules.duplication.wizard'
    _description = 'Duplicate Pricelist Rules Wizard'

    source_product_id = fields.Many2one(
        'product.template',
        string='Source Product',
        readonly=True,
        help="Product from which pricelist rules will be copied",
        default=lambda self: self.env.context.get('active_id')
    )

    target_product_id = fields.Many2one(
        'product.template',
        string='Target Product',
        help="Product to which pricelist rules will be duplicated",
        required=True
    )

    pricelist_id = fields.Many2one(
        'product.pricelist',
        string='Pricelist',
    )

    @api.onchange('pricelist_id')
    def _onchange_pricelist_id(self):
        return {
            'domain': {
                'pricelist_id': [('company_id', '=', self.env.company.id)]
            }
        }

    def action_duplicate_rules(self):
        """Main method to duplicate pricelist rules"""

        # Call the duplication method
        rules_created = self._duplicate_pricelist_rules()

        # Show success notification
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'message': _('Successfully created %d pricelist rules for %s') % (
                    rules_created, self.target_product_id.name
                ),
                'type': 'success',
                'sticky': False,
                'next': {
                    'type': 'ir.actions.act_window_close'
                }
            }
        }

    def _duplicate_pricelist_rules(self):
        """Duplicate pricelist rules from source to target product"""
        # Get all variants of source product
        source_variants = self.source_product_id.product_variant_ids

        if not source_variants:
            raise UserError(_("Source product has no variants."))

        # Check if target product has variants
        target_variants = self.target_product_id.product_variant_ids
        if not target_variants:
            raise UserError(_("Target product has no variants."))

        # Get all pricelist rules for source variants for the current BU
        domain = [
            '|',
            ('product_tmpl_id', '=', self.source_product_id.id),
            ('product_id', 'in', source_variants.ids),
        ]
        if self.pricelist_id:
            domain.append(('pricelist_id', '=', self.pricelist_id.id))

        source_rules = self.env['product.pricelist.item'].search(
            domain,
            order='applied_on, min_quantity desc, categ_id, id desc'
        )

        if not source_rules:
            raise UserError(_("No pricelist rules found for source product variants."))

        rules_created = 0

        # For each source rule, find matching target variant and duplicate
        for rule in source_rules:
            values_to_copy = {'product_tmpl_id': self.target_product_id.id}
            if rule.applied_on == '0_product_variant':
                source_variant = rule.product_id
                # Find matching target variant using the improved function
                matching_target_variant = self._find_matching_variant(source_variant, target_variants)

                if not matching_target_variant:
                    continue

                if self._should_duplicate_rule(rule, target_variant=matching_target_variant):
                    values_to_copy['product_id'] = matching_target_variant.id
                    rule.copy(values_to_copy)
                    rules_created += 1
            else:
                # Handle template level rules
                if self._should_duplicate_rule(rule, target_template=self.target_product_id):
                    #values_to_copy['product_tmpl_id'] = self.target_product_id.id
                    rule.copy(values_to_copy)
                    rules_created += 1

        return rules_created

    def _should_duplicate_rule(self, source_rule, target_variant=None, target_template=None):
        """
        Check if a rule should be duplicated by checking if an identical rule already exists
        """
        # Build base domain with common fields
        domain = [
            ('pricelist_id', '=', source_rule.pricelist_id.id),
            ('applied_on', '=', source_rule.applied_on),
            ('min_quantity', '=', source_rule.min_quantity),
            ('categ_id', '=', source_rule.categ_id.id)
        ]

        # Add product-specific domain based on applied_on
        if source_rule.applied_on == '0_product_variant':
            domain.append(('product_id', '=', target_variant.id))
            target_name = target_variant.name
        else:  # template level rule (applied_on == '1_product_template')
            domain.append(('product_tmpl_id', '=', target_template.id))
            target_name = target_template.name

        # Search for an existing identical rule
        identical_rule = self.env['product.pricelist.item'].search(domain, limit=1)

        # If an identical rule exists, don't duplicate
        if identical_rule:
            _logger.info(
                "Skipping duplication - identical rule already exists for %s %s (rule ID: %s)",
                "variant" if source_rule.applied_on == '0_product_variant' else "template",
                target_name,
                identical_rule.id
            )
            return False

        # If no identical rule exists, then duplicate
        return True

    def _find_matching_variant(self, source_variant, target_variants):
        """Find target variant with same attribute values as source variant"""
        source_attributes = source_variant.product_template_attribute_value_ids.mapped(
            'product_attribute_value_id'
        )

        for target_variant in target_variants:
            target_attributes = target_variant.product_template_attribute_value_ids.mapped(
                'product_attribute_value_id'
            )

            # Check if both variants have the same attribute values
            if set(source_attributes.ids) == set(target_attributes.ids):
                return target_variant

        _logger.info(
            "No matching variant found in target for source variant %s (%s)",
            source_variant.name, source_variant.id
        )

        return False