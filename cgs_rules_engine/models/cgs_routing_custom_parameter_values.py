from odoo import models, fields, api
from odoo.exceptions import ValidationError
from .cgs_routing_constants import INVOICES_ROUTING_TYPE, DELIVERY_SORT_OPTIONS

import logging

_logger = logging.getLogger(__name__)


class CgsCustomParameterValue(models.Model):
    _name = 'cgs.routing.custom.parameter.values'
    _description = 'Custom Parameter Value'
    _rec_name = 'value'

    custom_parameter_id = fields.Many2one('cgs.routing.custom.parameter', string="Parameter", required=True,
                                          ondelete='cascade')
    value = fields.Char(string="Value", tracking=True, required=True)

    @api.constrains('value', 'custom_parameter_id')
    def _check_unique_value_per_account(self):
        """
        Enforces that each value is unique (case-insensitive) across all parameters
        within the same account.
        """
        for record in self:
            if not record.value or not record.custom_parameter_id.account_id:
                continue

            normalized_value = record.value.strip().lower()
            account_id = record.custom_parameter_id.account_id.id

            potential_duplicates = self.search([
                ('custom_parameter_id.account_id', '=', account_id),
                ('id', '!=', record.id),
            ])

            if any((r.value or '').strip().lower() == normalized_value for r in potential_duplicates):
                raise ValidationError(
                    f"The value '{record.value}' already exists (case-insensitive) in this account."
                )

    def check_custom_parameter_value_contains(self, test_value, custom_parameter_id):
        query = """
            SELECT id FROM cgs_routing_custom_parameter_values
            WHERE custom_parameter_id = %s AND %s ILIKE '%%' || value || '%%'
        """
        self.env.cr.execute(query, (custom_parameter_id, test_value.lower()))
        results = self.env.cr.fetchall()
        matched_ids = [row[0] for row in results]
        return matched_ids

    def check_custom_parameter_value_matches(self, test_value, custom_parameter_id):
        """
        Returns a list of IDs from cgs.routing.custom.parameter.values
        where the value exactly matches (case-insensitive) the test_value
        and the custom_parameter_id matches.
        """
        normalized_input = test_value.strip().lower()

        records = self.env['cgs.routing.custom.parameter.values'].search([
            ('custom_parameter_id', '=', custom_parameter_id),
        ])

        matching_records = records.filtered(
            lambda r: r.value and r.value.strip().lower() == normalized_input
        )

        return matching_records.ids

    def _check_value_usage_in_conditions(self):
        """
        Check if this value is used in any conditions and prevent deletion if so.
        """
        for record in self:
            conditions = self.env['cgs.routing.conditions'].search([
                ('custom_parameter_selection', '=', record.custom_parameter_id.id),
                ('custom_parameter_value_selection', 'in', record.id)
            ])

            if conditions:
                condition_names = ", ".join(conditions.mapped('name'))
                raise ValidationError(
                    f"The value '{record.value}' cannot be deleted as it is being used in the following condition(s): {condition_names}."
                )

    @api.ondelete(at_uninstall=False)
    def _check_usage_before_delete(self):
        """
        Check if the value is used in any conditions before deletion
        """
        self._check_value_usage_in_conditions()

    @api.model
    def get_matching_invoice_routing_rule(
            self,
            account_id,
            entity_selection=None,
            jurisdiction_selection=None,
            custom_parameters=None,
            products_parameter_selection=None,
            matter_number_parameter_selection=None,
            orderer_parameter_selection=None,
            bill_group_selection=None,
            invoice_type_selection=None
    ):
        """
           Fetch the matching routing rule for Invoices based on provided selection values and custom parameters.

           This method evaluates invoice-type routing rules for a given account that matches all defined conditions.
           If no matching rule is found, it falls back to the account's default routing configuration.

           Parameters:
           ----------
           account_id : int
               The ID of the account to evaluate routing rules for.

           routing_type : Defaulted to 'Invoices'
               The routing type to evaluate (defaults to 'invoices'). This should usually remain unchanged unless
               explicitly testing different routing types.

           entity_selection : recordset of `cgs.entity`

           jurisdiction_selection : recordset of `res.country.state`

           products_parameter_selection : recordset of 'product.template'

           matter_number_parameter_selection : recordset of 'cgs.sale.order.matter.number.match'

           orderer_parameter_selection : recordset of 'res.partner'

           bill_group_selection : recordset of 'cgs.bill.group'

           invoice_type_selection : recordset of 'cgs.invoice.type'

           custom_parameters : list of dict
               A list of dictionaries, each containing:
                   - "name": str – the name of the custom parameter
                   - "values": list of str – string values to match

               Example:
                   [
                       {"name": "Invoice Type", "values": ["Consolidated", "Monthly"]},
                       {"name": "Client Tier", "values": ["Tier 1"]}
                   ]

           Returns:
           -------
           dict
               A dictionary containing routing result details:

               {
                   'rule_id': int or None,
                   'rule_name': str,
                   'to_recipients': list of str (emails),
                   'cc_recipients': list of str (emails),
                   'delivery_method': str,
                   'invoice_template': str,
                   'mailing_address': str,
               }

               If no rule matches, the result is populated using the default routing for the account.

           Example usage:
           --------
           result = self.env['cgs.routing.custom.parameter.values'].get_matching_invoice_routing_rule(
               account_id=42,
               entity_selection=self.env['cgs.entity'].browse([10, 11]),
               jurisdiction_selection=self.env['res.country.state'].browse([5]),
               products_parameter_selection = self.env['product.template'].browse([202, 198])
               matter_number_parameter_selection = self.env['cgs.sale.order.matter.number.match'].browse([17039])
               orderer_parameter_selection = self.env[res.partner].browse([])
               custom_parameters=[
                   {"name": "Invoice Type", "values": ["Consolidated"]},
                   {"name": "Urgency", "values": ["High"]}
               ],
               bill_group_selection=self.env['cgs.bill.group'].browse([1]),
               invoice_type_selection=self.env['cgs.invoice.type'].browse([1]),
           )

           """
        routing_type = INVOICES_ROUTING_TYPE

        rules = self.env['cgs.routing.rules'].search([
            ('account_id', '=', account_id),
            ('routing_type', '=', routing_type),
        ], order='sequence, id')

        custom_parameter_value_ids_matches = set()
        custom_parameter_value_ids_contains = set()

        if custom_parameters:
            for param in custom_parameters:
                param_name = param.get("name")
                value_list = param.get("values", [])

                if not param_name or not value_list:
                    continue

                # Look up parameter by name and account
                parameter = self.env['cgs.routing.custom.parameter'].search([
                    ('name', '=', param_name),
                    ('account_id', '=', account_id)
                ], limit=1)

                if not parameter:
                    continue

                for val in value_list:
                    clean_val = val.strip().lower()
                    if not clean_val:
                        continue

                    # "Contains"
                    contains_ids = self.env['cgs.routing.custom.parameter.values'] \
                        .check_custom_parameter_value_contains(clean_val, parameter.id)
                    custom_parameter_value_ids_contains.update(contains_ids)

                    # "Matches" (exact match)
                    matches_ids = self.env['cgs.routing.custom.parameter.values'].search([
                        ('custom_parameter_id', '=', parameter.id),
                        ('value', '=', clean_val),
                    ]).ids
                    custom_parameter_value_ids_matches.update(matches_ids)

        selection_values = {
            'entity_selection': set(entity_selection.ids) if entity_selection else set(),
            'jurisdiction_selection': set(jurisdiction_selection.ids) if jurisdiction_selection else set(),
            'custom_parameter_value_ids_matches': custom_parameter_value_ids_matches,
            'custom_parameter_value_ids_contains': custom_parameter_value_ids_contains,
            'products_parameter_selection': set(products_parameter_selection.ids) if products_parameter_selection else set(),
            'matter_number_parameter_selection': set(matter_number_parameter_selection.ids) if matter_number_parameter_selection else set(),
            'orderer_parameter_selection': set(orderer_parameter_selection.ids) if orderer_parameter_selection else set(),
            'bill_group_selection': set(bill_group_selection.ids) if bill_group_selection else set(),
            'invoice_type_selection': set(invoice_type_selection.ids) if invoice_type_selection else set(),
        }

        _logger.info("Selection values: %s", selection_values)

        matching_rule_data = rules.get_matching_rule_invoices(account_id, selection_values)

        if matching_rule_data:
            rule = matching_rule_data['rule']
            return {
                'rule_id': rule.id,
                'rule_name': rule.name,
                'to_recipients': matching_rule_data.get('to_recipients', []),
                'cc_recipients': matching_rule_data.get('cc_recipients', []),
                'mailing_address': self.env['cgs.routing.test.rules']._get_mailing_address(rule, account_id),
                'delivery_method': rule.delivery_method.name if rule.delivery_method else '',
                'invoice_template': matching_rule_data.get('invoice_template', []),
                'delivery_options': rule.delivery_options.mapped('name'),
                'pdf_csv_sort_default': dict(DELIVERY_SORT_OPTIONS).get(rule.pdf_csv_sort_default, '')
            }
        else:
            routing_default = self.env['cgs.routing.default']._ensure_default_routing_exists(account_id,routing_type)
            mailing_address = self.env['cgs.routing.test.rules']._get_mailing_address(routing_default, account_id)

            return {
                'rule_id': None,
                'rule_name': 'Default Routing',
                'to_recipients': routing_default.to_recipients_id.mapped('email'),
                'cc_recipients': routing_default.cc_recipients_id.mapped('email'),
                'delivery_method': routing_default.delivery_method.name if routing_default and routing_default.delivery_method else '',
                'invoice_template': routing_default.invoice_template if routing_default else [],
                'mailing_address': mailing_address,
                'delivery_options': routing_default.delivery_options.mapped('name'),
                'pdf_csv_sort_default': dict(DELIVERY_SORT_OPTIONS).get(routing_default.pdf_csv_sort_default, '')
            }
