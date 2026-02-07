import logging

from odoo import Command
from odoo import models, fields, api
from odoo.exceptions import ValidationError
from .cgs_routing_constants import SOP_ROUTING_TYPE, INVOICES_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE, DEFAULT_DELIVERY_METHOD, DEFAULT_DELIVERY_METHOD_INVOICE, DELIVERY_SORT_OPTIONS

_logger = logging.getLogger(__name__)

class CGSRoutingRules(models.Model):
    _name = 'cgs.routing.rules'
    _description = 'CGS Routing Rules'
    _order = 'sequence, id'
    _inherit = ['mail.thread', 'cgs.routing.audit.logs.mixin']
    _fields_to_track = {'pdf_csv_sort_default', 'delivery_options', 'name', 'sequence', 'condition_ids', 'to_recipients',
                       'cc_recipients', 'title', 'firstname',
                       'lastname', 'address1', 'address2', 'city', 'state', 'zip', 'country', 'company_name',
                       'delivery_method', 'invoice_template'}
    _audit_log_one_by_one = True
    _audit_post_message = True

    name = fields.Char(string="Name", required=True)
    account_id = fields.Many2one('res.partner', string="Account")
    priority = fields.Integer(string="Priority")
    active = fields.Boolean(string="Active", default=True)
    sequence = fields.Integer(string='Sequence')


    condition_ids = fields.Many2many(
        'cgs.routing.conditions',
        'cgs_routing_rules_condition_rel',
        'rule_id',
        'condition_id',
        string='Rule Conditions',
        tracking=True,
        domain="[('account_id', 'in', [account_id, False]), ('routing_type', '=', routing_type)]"
    )

    routing_type = fields.Char(
        string='Routing Type',
        default=lambda self: self.env.context.get('default_routing_type'),
        tracking=True,
        help="The routing type, automatically set based on the menu context."
    )

    delivery_method = fields.Many2one(
        'cgs.routing.delivery.method',
        string="Method of Delivery",
        required=True,
        tracking=True,
        help="Select the method of delivery for this routing rule.",
        default=lambda self: self._default_delivery_method(),
        domain=lambda self: self._get_delivery_method_domain()
    )

    delivery_options = fields.Many2many(
        "cgs.delivery.options",
        "cgs_rule_delivery_options_rel",
        "rule_id",
        "option_id",
        string="Delivery Options",
        default=lambda self: self.env.ref("cgs_rules_engine.delivery_option_pdf", raise_if_not_found=False)


    )

    to_recipients = fields.Many2many(
        'cgs.routing.rule.union',
        'cgs_to_recipients_rel',
        'rule_id',
        'id',
        domain=lambda self: self.get_union_account_domain(),
        string="To Recipients",
        help="Select secondary contacts to CC in the rule.",
    )
    cc_recipients = fields.Many2many(
        'cgs.routing.rule.union',
        'cgs_cc_recipients_rel',
        'rule_id',
        'id',
        domain=lambda self: self.get_union_account_domain(),
        string="CC Recipients",
        help="Select secondary contacts to CC in the rule.",
    )

    condition_count = fields.Integer(
        string="Condition Count",
        compute='_compute_condition_count',
        store=False
    )
    title = fields.Char(string="Title", tracking=True)
    firstname = fields.Char(tracking=True)
    lastname = fields.Char(tracking=True)
    address1 = fields.Char(string="Address 1", tracking=True)
    address2 = fields.Char(string="Address 2", tracking=True)
    city = fields.Char(string="City", tracking=True)
    state = fields.Many2one('res.country.state', string="State", tracking=True)
    zip = fields.Char(string="Zip", tracking=True)
    country = fields.Many2one('res.country', string="Country", tracking=True)
    company_name = fields.Char(string="Company Name", tracking=True)

    show_invoice = fields.Boolean(store=False, default=lambda self: self._compute_show_invoice())

    invoice_template = fields.Selection(selection=[('default', 'Default')], default='default')

    pdf_csv_sort_default = fields.Selection(DELIVERY_SORT_OPTIONS, string="PDF/CSV Sort Default", default=lambda self: self._default_pdf_csv_sort())

    def _default_pdf_csv_sort(self):
        routing_type = self.env.context.get('default_routing_type')
        return 'entity' if routing_type == INVOICES_ROUTING_TYPE else False

    @api.constrains('delivery_options')
    def _check_delivery_options(self):
        for rule in self:
            if rule.routing_type == INVOICES_ROUTING_TYPE:
                # Extract names of selected options
                option_names = rule.delivery_options.mapped("name")

                # Check if at least PDF or CSV is selected
                if not any(opt in option_names for opt in ["PDF", "CSV (Excel)"]):
                    raise ValidationError(
                        "At least one option is required between PDF and CSV."
                    )

    @api.constrains('invoice_template')
    def _check_invoice_fields_required(self):
        for rec in self:
            routing_type = self.env.context.get('default_routing_type')
            if routing_type == INVOICES_ROUTING_TYPE:
                if not rec.invoice_template:
                    raise ValidationError(
                        "Invoice Template is required for Invoice Routing Type.")

    def _compute_show_invoice(self):
        """
        Helper method which returns True
        if the routing type from context is INVOICES_ROUTING_TYPE,
        else False.
        """
        routing_type = self.env.context.get('default_routing_type', INVOICES_ROUTING_TYPE)
        return routing_type == INVOICES_ROUTING_TYPE

    @api.model
    def _default_delivery_method(self):
        """
        Pre-fill the Method of Delivery field with default value
        based on the routing_type field as per the routing type
        """
        routing_type = self.env.context.get('default_routing_type')
        res = self.env['cgs.routing.delivery.method']
        if routing_type == INVOICES_ROUTING_TYPE:
            res = res.search([('name', '=ilike', DEFAULT_DELIVERY_METHOD_INVOICE)], limit=1)
        else:
            res = res.search([('name', '=ilike', DEFAULT_DELIVERY_METHOD)], limit=1)
        return (res or res.search([], limit=1)).id

    def _get_delivery_method_domain(self):
        """
        Fetches the Method of Deliveries based on the routing_type
        for delivery_method field
        """
        routing_type = self.env.context.get('default_routing_type')
        domain = []

        if routing_type:
            normalized_routing_type = routing_type.lower()

            if INVOICES_ROUTING_TYPE in normalized_routing_type:
                domain.append(('routing_type', 'ilike', INVOICES_ROUTING_TYPE))
            else:
                domain.append(('routing_type', 'ilike', SOP_ROUTING_TYPE))
                domain.append(('routing_type', 'ilike', GOV_DOCS_ROUTING_TYPE))

        return domain

    @api.constrains('name', 'to_recipients', 'cc_recipients', 'condition_ids', 'title', 'firstname', 'lastname', 'address1', 'address2', 'city', 'state', 'zip', 'country', 'company_name')
    def _check_method_of_delivery(self):
        """
        Constraint to ensure that the selected method of delivery is active.
        """
        for record in self:
            if record.delivery_method and not record.delivery_method.active:
                raise ValidationError(
                    f"The selected method of delivery '{record.delivery_method.name}' is inactive and cannot be used."
                )


    @api.model
    def default_get(self, fields_list):
        values = super(CGSRoutingRules, self).default_get(fields_list)
        account_id = values.get("account_id") or self.env.context.get('default_account_id')
        current_routing_type = self.env.context.get('default_routing_type') or self.routing_type

        if account_id:
            default_routing = self.env['cgs.routing.default']
            default_route = default_routing._ensure_default_routing_exists(account_id,current_routing_type)
            if default_route:
                values.update({
                    'title': default_route.title or "",
                    'firstname': default_route.firstname or "",
                    'lastname': default_route.lastname or "",
                    'address1': default_route.address1 or "",
                    'address2': default_route.address2 or "",
                    'city': default_route.city or "",
                    'state': default_route.state.id or False,
                    'zip': default_route.zip or "",
                    'country': default_route.country.id or False,
                    'company_name': default_route.company_name,
                })
            else:
                _logger.warning(f"No default routing entry found for account ID: {account_id}")

        return values


    def get_matching_rule(self, selection_values):
        """
        Find the rule that matches the given conditions.
        """
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)
        account_id = self.env.context.get('default_account_id')

        matching_rules = self.search([('account_id', '=', account_id), ('routing_type', '=', routing_type)], order='sequence, id')  # Get all rules

        #Checks all conditions matched within a rule
        for rule in matching_rules:
            if all(condition.check_matching_condition(selection_values) for condition in rule.condition_ids):
                to_recipients = rule.to_recipients.mapped('email') or []
                cc_recipients = rule.cc_recipients.mapped('email') or []
                invoice_template = rule.invoice_template,
                return {
                    'rule': rule,
                    'to_recipients': to_recipients,
                    'cc_recipients': cc_recipients,
                    'invoice_template':invoice_template
                }


    @api.constrains('to_recipients', 'cc_recipients')
    def _check_recipients(self):
        for record in self:
            if not record.to_recipients and not record.cc_recipients:
                raise ValidationError(
                    "You must specify at least one recipient. Please fill in either 'To Recipients' or 'CC Recipients' field."
                )

    def get_union_account_domain(self):
        account_id = self.env.context.get('default_account_id')
        domain = []
        if account_id:
            domain = [
                ('account_id', '=', account_id),
                ('email', '!=', False)
            ]
        return domain

    def _get_contact_domain(self, account_id):
        """
        Returns the common domain to filter contacts for a given account.

        Args:
            account_id (int): ID of the account to filter contacts.

        Returns:
            list: A domain filter for contact records.
        """
        return [
            ('parent_id', '=', account_id),
            ('email', '!=', False),
            ('cgs_type', '=', 'contact'),
        ]

    @api.onchange('account_id')
    def _onchange_account_id(self):
        """
        Reset recipients and set dynamic domains when account_id changes.
        """
        self.to_recipients = False
        self.cc_recipients = False
        account_id = self.account_id.id or self.env.context.get('default_account_id')
        if account_id:
            return {
                'domain': {
                    'to_recipients': self._get_contact_domain(account_id),
                    'cc_recipients': self._get_contact_domain(account_id),
                }
            }

    @api.onchange('to_recipients')
    def _onchange_to_recipients(self):
        """
        Exclude selected 'to_recipients' and newly added emails from 'cc_recipients' dropdown.
        """
        account_id = self.account_id.id or self.env.context.get('default_account_id')

        if account_id:
            to_recipient_emails = set(self.to_recipients.mapped('email'))

            to_recipient_ids = set(self.to_recipients.ids)

            primary_contacts = self.env['res.partner'].search([
                ('parent_id', '=', account_id),
                ('email', '!=', False),
                ('cgs_type', '=', 'contact')
            ])
            primary_contact_ids = set(primary_contacts.ids)

            exclude_ids = to_recipient_ids.intersection(primary_contact_ids)
            _logger.info(f"IDs to exclude from 'cc_recipients': {exclude_ids}")

            return {
                'domain': {
                    'cc_recipients': [
                        ('account_id', '=', account_id),
                        ('email', '!=', False),

                    ]
                }
            }
        else:
            _logger.warning("No account_id found in context or record!")

    @api.onchange('cc_recipients')
    def _onchange_cc_recipients(self):
        """
        Exclude selected 'cc_recipients' from 'to_recipients' dropdown.
        """
        account_id = self.account_id.id or self.env.context.get('default_account_id')
        if account_id:
            return {
                'domain': {
                    'to_recipients': [
                        ('account_id', '=', account_id),
                        ('email', '!=', False),
                    ]
                }
            }

    @api.constrains('name')
    def _check_duplicate_name(self):
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)
        for rule in self:
            existing_rule = self.env['cgs.routing.rules'].search(
                [('name', '=', self.name), ('id', '!=', self.id), ('account_id', '=', self.account_id.id),
                 ('routing_type', '=', routing_type)], limit=1)
            if existing_rule:
                raise ValidationError(f"Duplicate rule name found: '{rule.name}'. Please choose a unique name.")


    @api.constrains('condition_ids')
    def _check_conditions_exist(self):
        """
        Constraint method to validate routing rule conditions with specific requirements:
        1. A rule can have a condition not used in other rules entirely
        2. A rule can have a subset of conditions, but not an exact match of conditions

        Raises:
        -------
        ValidationError
            If a routing rule violates the conditions uniqueness constraint.
        """
        for rule in self:
            # Ensure at least one condition exists
            if not rule.condition_ids:
                raise ValidationError("Each routing rule must have at least one condition. "
                                      "Please add a condition to proceed.")

            # Check for existing rules with the same set of conditions
            existing_rules = self.env['cgs.routing.rules'].search([
                ('id', '!=', rule.id),  # Exclude current rule
                ('routing_type', '=', rule.routing_type),  # Same routing type
                ('account_id', '=', rule.account_id.id)  # Same account
            ])

            # Convert conditions to a sorted set for comparison
            current_conditions = set(rule.condition_ids.ids)

            for existing_rule in existing_rules:
                existing_conditions = set(existing_rule.condition_ids.ids)

                # Check if the current rule's conditions are exactly the same as an existing rule
                if current_conditions == existing_conditions:
                    raise ValidationError(
                        f"A routing rule with identical conditions already exists. "
                        f"Rule: {existing_rule.name}. "
                        "Please modify the conditions to create a unique rule."
                    )

    @api.depends('condition_ids')
    def _compute_condition_count(self):
        for rule in self:
            rule.condition_count = len(rule.condition_ids)

    def confirm_unlink(self):
        res = self.env.ref("cgs_rules_engine.action_cgs_rules_delete").read()[0]
        res["res_id"] = self.id
        return res

    def action_unlink(self):
        """ Permanently delete the selected record(s). """
        for record in self:
            self.env['cgs.routing.audit.logs'].log_deletion(record)
        self.unlink()

    def unlink(self):
        """
        Log deletions for audit purposes before permanently removing selected records.
        Then, reset sequence numbers for remaining rules.
        """
        account_routing_set = set()

        for record in self:
            # Log deletion before removing the record
            self.env['cgs.routing.audit.logs'].log_deletion(record)

            # Store account_id and routing_type for sequence resetting
            account_routing_set.add((record.account_id.id, record.routing_type))

        res = super(CGSRoutingRules, self).unlink()

        # Reset sequence for remaining rules in affected accounts & routing types
        for (account_id, routing_type) in account_routing_set:
            remaining_rules = self.env['cgs.routing.rules'].search([
                ('account_id', '=', account_id),
                ('routing_type', '=', routing_type)
            ], order="sequence, id")

            for index, rule in enumerate(remaining_rules, start=1):
                rule.sequence = index

        return res

    def _process_recipient_field(self, field_name, account_id):
        """
        Generic function to process recipient fields.
        """
        processed_list = []
        field_value = getattr(self, field_name)

        for email in field_value:
            if email.id > 0:

                existing_email = email.copy_to_mailing_list()

                processed_list.append(Command.unlink(email.id))
                processed_list.append(Command.link(existing_email.id))

        return processed_list

    def _store_new_emails(self):
        """
        This function identifies emails in the `to_recipients` and `cc_recipients` fields
        that are not primary contacts (res.partner) and stores these non-primary contact
        emails in the `cgs.routing.rule.mailinglist` table.
        """
        if self.env.context.get("_store_new_emails"):
            return

        for rule in self:
            account_id = rule.account_id.id

            to_recipients_commands = rule._process_recipient_field('to_recipients', account_id)
            cc_recipients_commands = rule._process_recipient_field('cc_recipients', account_id)
            if to_recipients_commands or cc_recipients_commands:
                rule.with_context(_store_new_emails=True).write({
                    'to_recipients': to_recipients_commands,
                    'cc_recipients': cc_recipients_commands
                })

    @api.model
    def create(self, vals):
        """
        Handle rule creation or update by completely replacing the condition_ids with the new set.
        """
        account_id = vals.get("account_id") or self.env.context.get('default_account_id')
        is_importing = self.env.context.get('import_file', False)
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)

        if is_importing and routing_type == INVOICES_ROUTING_TYPE:
            raise ValidationError(
                f"Import feature not available for Invoicing "
            )

        # When creating a rule from the view, determine sequence based on account_id & routing_type
        if not is_importing:
            last_rule = self.search([
                ('account_id', '=', account_id), ('routing_type', '=', routing_type)
            ], order="sequence desc", limit=1)

            max_sequence = last_rule.sequence if last_rule else 0
            vals['sequence'] = max_sequence + 1

        if is_importing:
            rule_name = vals.get('name')
            condition_ids = vals.get('condition_ids', [])

            if not condition_ids or not condition_ids[0][2]:
                raise ValidationError(
                    f"Each routing rule must have at least one condition. Please add a condition to proceed. "
                    f"Error at rule '{rule_name}'."
                )

            condition_ids_list = condition_ids[0][2]
            existing_conditions = self.env['cgs.routing.conditions'].browse(condition_ids_list)
            if not existing_conditions:
                raise ValidationError(
                    f"The following conditions do not exist in the system: {', '.join(map(str, condition_ids_list))}. "
                    f"Error at rule '{rule_name}'."
                )

            vals['condition_ids'] = [Command.set(existing_conditions.ids)]

            existing_rule = self.search(
                [('name', '=', rule_name), ('account_id', '=', account_id), ('routing_type', '=', routing_type)],
                limit=1
            )

            if existing_rule:
                existing_rule.write(vals)
                return existing_rule

        record = super(CGSRoutingRules, self).create(vals)

        self.env['cgs.routing.audit.logs'].log_creation(record)

        record._store_new_emails()

        return record

    def write(self, vals):
        """
        Override the write method to:
        1. Log changes in `name`, `sequence`, `condition_ids`, `to_recipients`, and `cc_recipients`.
        2. Store newly added emails in CGSRoutingRuleMailingList when `to_recipients` or `cc_recipients` are modified.
        """

        result = super(CGSRoutingRules, self).write(vals)

        if 'to_recipients' in vals or 'cc_recipients' in vals:
            self._store_new_emails()

        return result

    def get_matching_rule_invoices(self, account_id, selection_values):
        """
        Method to evaluate rule match using array-based selection values for Invoice Routing Type
        """
        routing_type = INVOICES_ROUTING_TYPE

        matching_rules = self.search([('account_id', '=', account_id), ('routing_type', '=', routing_type)], order='sequence, id')  # Get all rules

        #Checks all conditions matched within a rule
        for rule in matching_rules:
            if all(condition.get_matching_conditions_invoices(selection_values) for condition in rule.condition_ids):
                to_recipients = rule.to_recipients.mapped('email') or []
                cc_recipients = rule.cc_recipients.mapped('email') or []
                invoice_template = rule.invoice_template,
                return {
                    'rule': rule,
                    'to_recipients': to_recipients,
                    'cc_recipients': cc_recipients,
                    'invoice_template':invoice_template
                }
