import logging

from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import CRITERIA_ACCOUNT
from odoo import Command
import logging
from .cgs_routing_constants import CONDITION_PARAMETERS, OPERATOR_MAPPING, DEFAULT_OPERATOR ,SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE ,INVOICES_ROUTING_TYPE

_logger = logging.getLogger(__name__)

class CgsRoutingConditions(models.Model):
    _name = 'cgs.routing.conditions'
    _description = 'CGS Routing Rules Conditions'
    _inherit = ['mail.thread', 'cgs.routing.audit.logs.mixin']
    _fields_to_track = {'invoice_type_selection','bill_group_selection','name','entity_selection', 'jurisdiction_selection', 'document_type_selection','custom_parameter_selection', 'custom_parameter_value_selection', 'orderer_parameter_selection', 'matter_number_parameter_selection','case_type_selection','products_parameter_selection'}
    _audit_log_one_by_one = True
    _audit_post_message = True

    _sql_constraints = [
        # Updated constraint to check uniqueness across account_id and routing_type
        ('condition_name_unique', 'unique(name,account_id,routing_type)',
         'Condition Name must be unique per Account and Routing Type!'),
        (
            'routing_type_check',
            "CHECK(routing_type IN ('{0}', '{1}','{2}'))".format(SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE, INVOICES_ROUTING_TYPE),
            "Invalid routing type!"
        ),
    ]

    name = fields.Char(string='Condition Name', required=True, index=True)
    account_id = fields.Many2one('res.partner', string='Account', domain=CRITERIA_ACCOUNT, required=True)
    number_of_values = fields.Integer(string="No of Values", compute='_compute_selected_values', store=False)


    routing_type = fields.Char(
        string='Routing Type',
        default=lambda self: self.env.context.get('default_routing_type'),
        readonly=True,
        help="The routing type, automatically set based on the menu context."
    )

    routing_condition_field_type = fields.Many2one(
        'cgs.routing.fields.mapping',
        string="Condition Parameters",
        domain=lambda self: self._get_sop_condition_parameter_domain(),
        help="Displays Condition Parameters related to SOP routing type.",
        required=True
    )

    routing_condition_field_type_name = fields.Selection(related="routing_condition_field_type.conditions_parameter")

    operator = fields.Selection(
        [('empty', ''), ('contains', 'Contains'), ('matches', 'Matches')],
        string="Operator",
        compute='_compute_operator',
        store=True,  # Store the value in database
        readonly=False  # Allow editing
    )

    @api.depends('routing_condition_field_type.conditions_parameter')
    def _compute_operator(self):
        """Set operator value based on routing_condition_field_type.conditions_parameter"""
        for record in self:
            condition_parameter = record.routing_condition_field_type.conditions_parameter
            if condition_parameter == 'custom_parameter_selection':
                # Default to 'matches' for custom parameter if not already set
                if not record.operator:
                    record.operator = 'matches'
            else:
                # For other types, use the existing mapping logic
                mapped_operator = OPERATOR_MAPPING.get(condition_parameter, DEFAULT_OPERATOR)
                # Convert any unsupported operators to 'matches'
                record.operator = mapped_operator if mapped_operator in ['contains', 'matches'] else 'matches'

    selected_values = fields.Char(string="Selected Values", compute='_compute_selected_values')

    entity_selection = fields.Many2many('cgs.entity', domain=lambda self: self._get_account_domain(),string="Entity Name")
    jurisdiction_selection = fields.Many2many('res.country.state',domain="[('country_id.name', '=', 'United States')]", string="Jurisdiction")
    document_type_selection = fields.Many2many(
        'cgs.document.type',
        domain="[('routing_type', '=', context.get('default_routing_type'))]",
        string="Document Type")

    custom_parameter_selection = fields.Many2one(
        'cgs.routing.custom.parameter',
        domain="[('account_id', '=', account_id)]",
        string="Custom Parameter")

    custom_parameter_value_selection = fields.Many2many(
        'cgs.routing.custom.parameter.values',
        string="Value",
        domain="[('custom_parameter_id', '=', custom_parameter_selection)]"
    )

    products_parameter_selection = fields.Many2many(
        'product.template',
        string="Product Value",
    )

    matter_number_parameter_selection = fields.Many2many(
        'cgs.sale.order.matter.number.match',
        string="Matter Number Values",
        domain="[('ordered_for_id', '=', account_id)]"
    )

    orderer_parameter_selection = fields.Many2many(
        'res.partner',
        string="Orderer",
        domain = "[('cgs_type', '=', 'contact'), ('parent_id', '=', account_id)]",
    )

    #model ( Order_id , ordered_for = account_id , matter_number )

    case_type_selection = fields.Many2many(
        'cgs.case.type',
        string="Case Type",
        context={'default_view_id': 'view_cgs_case_type_dropdown_tree', 'no_create': True, 'active_test':False},
    )

    show_default_routing_message = fields.Boolean(
        string="Show Default Routing Message",
        default=False,
        store=True
    )

    bill_group_selection = fields.Many2one('cgs.bill.group', domain=lambda self: self._get_account_domain(),string="Bill Group")
    invoice_type_selection = fields.Many2many('cgs.invoice.type',string="Invoice Type")

    @api.onchange('custom_parameter_selection')
    def _onchange_custom_parameter_selection(self):
        """Clear selected values when parameter changes"""
        for record in self:
            # Reset the selected values when the parameter changes
            record.custom_parameter_value_selection = [Command.clear()]

    @api.model
    def default_get(self, fields_list):
        defaults = super(CgsRoutingConditions, self).default_get(fields_list)
        account_id = defaults.get('account_id')
        if account_id:
            default_routing = self.env['cgs.routing.default'].search([
                ('account_id', '=', account_id)
            ], limit=1)

            defaults.update({
                "show_default_routing_message": not default_routing
            })

        else:
            defaults.update({
                "show_default_routing_message": False
            })

        return defaults

    def check_matching_condition(self, selection_values):
        """
        Check if the condition matches based on selection values.
        This method handles both set and single-value conditions.
        """
        matched = False

        field_value = getattr(self, self.routing_condition_field_type.conditions_parameter, None)

        if field_value is None:
            return matched

        if self.routing_condition_field_type.conditions_parameter == 'custom_parameter_selection':
            operator = self.operator              
            if operator == 'matches':
                match_set = selection_values.get('custom_parameter_selection_matches')
                expected_value_ids = self.custom_parameter_value_selection.ids
                matched = bool(match_set & set(expected_value_ids))
            else:
                contains_set = selection_values.get('custom_parameter_selection_contains')
                expected_value_ids = self.custom_parameter_value_selection.ids
                matched = bool(contains_set & set(expected_value_ids))
        
        else:
            if isinstance(selection_values.get(self.routing_condition_field_type.conditions_parameter), set):
                matched = bool(selection_values.get(self.routing_condition_field_type.conditions_parameter) & set(
                    field_value.ids or []))

            else:
                matched = selection_values.get(self.routing_condition_field_type.conditions_parameter) in field_value.ids

        return matched

    def _compute_selected_values(self):
        for record in self:
            if record.routing_condition_field_type_name:
                if record.routing_condition_field_type_name == 'custom_parameter_selection':
                    values = record.with_context(active_test=False).custom_parameter_value_selection.mapped('value')
                    record.selected_values = ', '.join(values)
                    record.number_of_values = len(values)
                else:
                    values = record.with_context(active_test=False)[record.routing_condition_field_type_name].mapped('name')
                    record.selected_values = ', '.join(values)
                    record.number_of_values = len(values)
            else:
                record.selected_values = False
                record.number_of_values = 0

    def _get_sop_condition_parameter_domain(self):
        """Get domain for condition parameters based on selected routing type"""
        routing_type = self.env.context.get('default_routing_type')
        if routing_type:
            return [('routing_type', '=', routing_type)]
        return []

    @api.ondelete(at_uninstall=False)
    def _check_rule_references(self):
        """Helper method to check for rule references and raise ValidationError if found."""
        for condition in self:
            referencing_rules = self.env['cgs.routing.rules'].search([
                ('condition_ids', 'in', condition.id)
            ])
            if referencing_rules:
                rule_names = ", ".join(referencing_rules.mapped('name'))
                raise ValidationError(
                    f"The condition '{condition.name}' cannot be deleted as it is being used in the following rule(s): {rule_names}."
                )
            self.env['cgs.routing.audit.logs'].log_deletion(condition)

    def confirm_unlink(self):
        res = self.env.ref("cgs_rules_engine.action_cgs_conditions_delete").read()[0]
        res["res_id"] = self.id
        return res

    def action_unlink(self):
        """Custom delete action for the button."""
        return self.unlink()

    def _get_account_domain(self):
        context_id = self.env.context.get('default_account_id')
        if context_id:
            return [('account_id', '=', context_id)]
        return []

    @api.constrains('entity_selection')
    def _check_matching_entities(self):
        for record in self:
            # Validate that `entity_selection` contains valid entities
            if record.entity_selection:
                entity_ids = [entity.id for entity in record.entity_selection]
                account_id = record.account_id.id

                for entity_id in entity_ids:
                    entity = self.env['cgs.entity'].browse(entity_id)
                    entity_name = entity.name if entity else None

                    if entity_name:
                        matched_entity = self.env['cgs.entity'].search([
                            ('account_id', '=', account_id),
                            ('name', '=', entity_name)
                        ], limit=1)

                        if not matched_entity:
                            raise ValidationError(
                                f"No matching entity found for entity name '{entity_name}' associated with account ID '{account_id}'"
                            )
                    else:
                        raise ValidationError(
                            f"Entity with ID '{entity_id}' is not valid or doesn't exist."
                        )

    @api.constrains('selected_values', 'entity_selection', 'jurisdiction_selection', 'document_type_selection','case_type_selection','custom_parameter_selection','custom_parameter_value_selection','products_parameter_selection','matter_number_parameter_selection', 'orderer_parameter_selection','operator')
    def _check_selected_values(self):
        """Ensure selected_values is not empty."""
        for record in self:
            if not record.selected_values:
                raise ValidationError("Please select at least one value.")
            if not record.operator or record.operator == 'empty':
                raise ValidationError("Operator must be selected and cannot be blank.")
            if record.routing_condition_field_type_name == 'custom_parameter_selection' and not record.custom_parameter_value_selection:
                raise ValidationError("Custom Parameter Value must be selected.")

    @api.model
    def create(self, vals):
        """
        Override the create method to handle special cases during imports,
        such as parsing entity_selection and validating case_type_selection.
        """
        current_routing_type = self.env.context.get('default_routing_type')
        is_importing = self.env.context.get('import_file', False)

        if is_importing and current_routing_type == INVOICES_ROUTING_TYPE:
            raise ValidationError(
                 f"Import feature not available for Invoicing "
            )

        vals['show_default_routing_message'] = False

        for field in self._fields:
            if field in vals and isinstance(vals[field], str):
                vals[field] = vals[field].strip()

        if is_importing:
            routing_field_id = vals.get('routing_condition_field_type')
            if routing_field_id:
                routing_field = self.env['cgs.routing.fields.mapping'].browse(routing_field_id)

                if routing_field.conditions_parameter == 'custom_parameter_selection':
                    custom_param_name = vals.get('custom_parameter', '').strip()
                    value_names = vals.get('value', '').split(',') if vals.get('value') else []
                    value_names = [v.strip() for v in value_names if v.strip()]

                    if custom_param_name:
                        # Check if custom parameter exists
                        custom_parameter = self.env['cgs.routing.custom.parameter'].search([
                            ('name', '=', custom_param_name),
                            ('routing_type', '=', current_routing_type),
                        ], limit=1)

                        if not custom_parameter:
                            # Create new custom parameter
                            custom_parameter = self.env['cgs.routing.custom.parameter'].create({
                                'name': custom_param_name,
                                'routing_type': current_routing_type,
                            })

                        vals['custom_parameter_selection'] = custom_parameter.id

                    # Process custom parameter values (allowing free selection)

                    commands = []
                    for value_name in value_names:
                        value = self.env['cgs.routing.custom.parameter.value'].search([
                            ('name', '=', value_name),
                            ('routing_type', '=', current_routing_type),
                        ], limit=1)

                        if value:
                            # If the value exists, link it
                            commands.append(Command.link(value.id))
                        else:
                            # If the value doesn't exist, create it
                            commands.append(Command.create({
                                'name': value_name,
                                'custom_parameter_id': custom_parameter.id,
                                'routing_type': current_routing_type,
                            }))

                    if commands:
                        vals['custom_parameter_value_selection'] = commands

                else:
                    # Keep default behavior for all other parameters
                    vals['custom_parameter_value_selection'] = [Command.clear()] # Enforce restriction
                    vals['custom_parameter_selection'] = False

        if is_importing and current_routing_type == GOV_DOCS_ROUTING_TYPE:
            if 'case_type_selection' in vals and vals.get('case_type_selection'):
                raise ValidationError("Values are not allowed in the 'Case Type' column for GovDocs imports.")

            routing_field_id = vals.get('routing_condition_field_type')
            if routing_field_id:
                routing_field = self.env['cgs.routing.fields.mapping'].browse(routing_field_id)
                updated_routing_field = self.env['cgs.routing.fields.mapping'].search([
                    ('conditions_parameter', '=', routing_field.conditions_parameter),
                    ('routing_type', '=', current_routing_type)
                ], limit=1)
                if updated_routing_field:
                    vals['routing_condition_field_type'] = updated_routing_field.id

        record = super(CgsRoutingConditions, self).create(vals)
        self.env['cgs.routing.audit.logs'].log_creation(record)
        return record


    def _check_case_type_selection(self):
        """
        Constraint to validate that no inactive case types are present in the selection.
        """
        for record in self:
            inactive_case_types = record.case_type_selection.filtered(lambda ct: not ct.active)
            if inactive_case_types:
                deleted_records = ', '.join(inactive_case_types.mapped('name'))
                raise ValidationError(
                    f"The following case types are inactive and must be removed to proceed: {deleted_records}."
                )

    def write(self, vals):
        """
        Override the write method to log changes in fields for conditions page,
        handle many-to-many relationships, and validate deleted records.
        """
        result = super(CgsRoutingConditions, self).write(vals)

        self._check_case_type_selection()

        return result

    def action_open_condition_details(self):
        """
        Open the form view of the selected condition in a popup using a transient wizard.
        """
        return {
            'type': 'ir.actions.act_window',
            'name': 'Condition Details',
            'res_model': 'cgs.condition.details.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('cgs_rules_engine.view_condition_details_wizard_form').id,
            'target': 'new',
            'context': {'active_id': self.id},
        }

    def name_search(self, name='', args=None, operator='ilike', limit=100):
        context = self.env.context
        args = list(args) if args else []
        if name and operator == '=' and context.get("import_file"):
            account_id = context.get('default_account_id')
            routing_type = context.get('default_routing_type')
            # Add checks for both account_id and routing_type
            if account_id and all(a[0] != 'account_id' for a in args):
                args += [("account_id", "=", account_id)]
            if routing_type and all(a[0] != 'routing_type' for a in args):
                args += [("routing_type", "=", routing_type)]
        return super().name_search(name, args=args, operator=operator, limit=limit)

    def get_matching_conditions_invoices(self, selection_values):
        """
        Internal method to evaluate condition match using array-based selection values.
        Handles 'matches' and 'contains' logic for custom parameters for Invoices Routing Type
        """

        matched = False
        param_type = self.routing_condition_field_type.conditions_parameter
        field_value = getattr(self, param_type, None)

        if field_value is None:
            return matched

        if param_type == 'custom_parameter_selection':
            operator = self.operator

            expected_value_ids = set(self.custom_parameter_value_selection.ids)

            if operator == 'matches':
                actual_ids = selection_values.get('custom_parameter_value_ids_matches', set())
                matched = expected_value_ids.issubset(actual_ids)
            else:  # 'contains'
                actual_ids = selection_values.get('custom_parameter_value_ids_contains', set())
                matched = bool(expected_value_ids & actual_ids)

        else:
            selection = selection_values.get(param_type)

            if not selection:
                return False

            if hasattr(selection, 'ids'):
                matched = bool(set(field_value.ids) & set(selection.ids))
            elif isinstance(selection, (list, set)):
                matched = bool(set(field_value.ids) & set(selection))
            else:
                matched = selection in field_value.ids

        return matched