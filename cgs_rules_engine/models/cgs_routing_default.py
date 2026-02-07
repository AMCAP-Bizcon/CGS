from odoo import models, fields, api, Command
from odoo.exceptions import ValidationError
import logging
from .cgs_routing_constants import DEFAULT_DELIVERY_METHOD, SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE, INVOICES_ROUTING_TYPE, DEFAULT_DELIVERY_METHOD_INVOICE,DELIVERY_SORT_OPTIONS

_logger = logging.getLogger(__name__)

class CGSRoutingDefault(models.Model):
    _name = 'cgs.routing.default'
    _description = 'CGS Routing Default'
    _inherit = ['mail.thread', 'cgs.routing.audit.logs.mixin']
    _fields_to_track = {'pdf_csv_sort_default','delivery_options','to_recipients_id', 'cc_recipients_id', 'title', 'firstname', 'lastname', 'address1', 'address2', 'city',
                           'state', 'zip', 'country', 'company_name', 'delivery_method'}
    _audit_log_one_by_one = True
    _audit_post_message = True

    _sql_constraints = [
        ('unique_account_routing_type', 'UNIQUE(account_id, routing_type)',
         'A default routing entry already exists for this account and routing type.')
    ]
    _rec_name = 'name'

    # Add a computed field for the display name
    name = fields.Char(default="Default Routing", store=True)

    warning_message = fields.Char(store=False, readonly=True)
    show_warning = fields.Boolean(string="Show Warning", default=False, store=True)

    account_id = fields.Many2one('res.partner', string="Account")
    to_recipients_id = fields.Many2many(
        'cgs.routing.rule.union',
        'cgs_default_to_recipients_rel',
        'default_rule_id',
        'id',
        string="To Recipient",
        domain=lambda self: self._fetch_union_model_domain(),
        help="Select a recipient email from the dropdown"
    )
    cc_recipients_id = fields.Many2many(
        'cgs.routing.rule.union',
        'cgs_default_cc_recipients_rel',
        'default_rule_id',
        'id',
        domain=lambda self: self._fetch_union_model_domain(),
        string="CC Recipients",
        help="Select a CC email from the dropdown",
    )

    delivery_method = fields.Many2one(
        'cgs.routing.delivery.method',
        string="Method of Delivery",
        required=True,
        default=lambda self: self._default_delivery_method(),
        domain=lambda self: self._get_delivery_method_domain()

    )

    delivery_options = fields.Many2many(
        "cgs.delivery.options",
        "cgs_default_delivery_options_rel",
        "default_rule_id",
        "option_id",
        string="Delivery Options",
        default=lambda self: self.env.ref("cgs_rules_engine.delivery_option_pdf", raise_if_not_found=False)

    )

    pdf_csv_sort_default = fields.Selection(DELIVERY_SORT_OPTIONS, string="PDF/CSV Sort Default", default=lambda self: self._default_pdf_csv_sort())

    routing_type = fields.Char(
        string='Routing Type',
        store=True,
        help="The routing type, automatically set based on the menu context."
    )


    to_recipients_email = fields.Char(string="TO Recipient Email", compute="_compute_to_email_of_recipient", store=True, readonly=True)
    cc_recipients_email = fields.Char(string="CC Recipient Email", compute="_compute_cc_email_of_recipient", store=True,
                                      readonly=True)
    title = fields.Char(string="Title")
    firstname = fields.Char()
    lastname = fields.Char()
    address1 = fields.Char(string="Address 1")
    address2 = fields.Char(string="Address 2")
    city = fields.Char(string="City")
    state = fields.Many2one('res.country.state', string="State")
    zip = fields.Char(string="Zip")
    country = fields.Many2one('res.country', string="Country")
    company_name = fields.Char(string="Company Name")

    show_invoice = fields.Boolean(store=False, default=lambda self: self._compute_show_invoice())

    invoice_template = fields.Selection(selection=[('default', 'Default')], default='default')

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
                        "At least one option is required between PDF and CSV.")

    def _compute_show_invoice(self):
        """
        Helper method which returns True
        if the routing type from context is INVOICES_ROUTING_TYPE,
        else False.
        """
        routing_type = self.env.context.get('default_routing_type', INVOICES_ROUTING_TYPE)
        return routing_type == INVOICES_ROUTING_TYPE

    @api.model
    def default_get(self, fields_list):
        defaults = super(CGSRoutingDefault, self).default_get(fields_list)
        account_id = defaults.get("account_id") or self.env.context.get('default_account_id')
        current_routing_type = defaults.get("routing_type") or self.env.context.get('default_routing_type', INVOICES_ROUTING_TYPE)
        if account_id:
            other_contacts = self._find_relevant_contacts(account_id,current_routing_type)
            primary_contact = other_contacts[0] if other_contacts else self._get_first_primary_contact(account_id)
            recipients = other_contacts.ids if other_contacts else primary_contact.ids
            if primary_contact:
                mailinglist_model = self.env['cgs.routing.rule.mailinglist']
                existing_email = mailinglist_model.search(
                    [('account_id', '=', account_id), ('email', '=', primary_contact.email)], limit=1
                )
                _logger.info(f"primary {primary_contact.function}")
                # Common contact details
                contact_details = {'title': primary_contact.function or "",
                                   'firstname': primary_contact.first_name or "",
                                   'lastname': primary_contact.last_name or "",
                                   'address1': primary_contact.street or "",
                                   'address2': primary_contact.street2 or "",
                                   'city': primary_contact.city or "",
                                   'state': primary_contact.state_id.id or False,
                                   'zip': primary_contact.zip or "",
                                   'country': primary_contact.country_id.id or False,
                                   'company_name': primary_contact.name or "",
                                   'to_recipients_email': primary_contact.email or "",
                                   'to_recipients_id': [(6, 0, [-existing_email.id])] if existing_email else [
                                       (6, 0, recipients)]}
                # Assign correct recipient list
                defaults.update(contact_details)
            else:
                defaults.update({
                    "warning_message": "No primary contact is present for the selected account.",
                    "show_warning": True
                })
        return defaults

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

    @api.constrains('invoice_template')
    def _check_invoice_fields_required(self):
        for rec in self:
            routing_type = self.env.context.get('default_routing_type')
            if routing_type == INVOICES_ROUTING_TYPE:
                if not rec.invoice_template:
                    raise ValidationError(
                        "Invoice Template is required for Invoice Routing Type.")

    @api.model
    def _get_first_primary_contact(self, account_id):
        """Retrieve the first primary contact for the given account."""
        return self.env['res.partner'].search([
            ('parent_id', '=', account_id),
            ('category_id.name', 'ilike', 'primary'),
            ('cgs_type', '=', 'contact')
        ], limit=1)  # Fetch only the first result

    @api.model
    def _find_relevant_contacts(self, account_id, routing_type=None):
        """
        Retrieve the relevant contact for the given account based on routing type.

        For 'invoices', fetch contacts with category 'billing'.
        For others like 'sop' and 'gov', fetch contacts with category 'primary'.
        """
        domain = [
            ('parent_id', '=', account_id),
            ('cgs_type', '=', 'contact')
        ]

        routing_type = routing_type or self._context.get('default_routing_type')
        category_name = ''
        if routing_type == INVOICES_ROUTING_TYPE:
            category_name = 'billing'
        else:
            category_name = 'primary'

        if category_name:
            domain.append(('category_id.name', 'ilike', category_name))

        return self.env['res.partner'].search(domain)

    @api.depends('to_recipients_id')
    def _compute_to_email_of_recipient(self):
        for record in self:
            record.to_recipients_email = ', '.join(rec.email for rec in record.to_recipients_id if rec.email) or False
            _logger.info(f"Recipient email {record.to_recipients_email}")

    @api.depends('cc_recipients_id')
    def _compute_cc_email_of_recipient(self):
        for record in self:
            record.cc_recipients_email = ', '.join(rec.email for rec in record.cc_recipients_id if rec.email) or False
            _logger.info(f"Recipient email {record.cc_recipients_email}")

    @api.constrains('to_recipients_id', 'cc_recipients_id')
    def _check_recipients(self):
        for record in self:
            if not record.to_recipients_id and not record.cc_recipients_id:
                raise ValidationError(
                    "You must specify at least one recipient. Please fill in either 'To Recipients' or 'CC Recipients' field."
                )

    @api.constrains('to_recipients_id', 'cc_recipients_id', 'title', 'firstname', 'lastname', 'address1', 'address2', 'city', 'state', 'zip', 'country', 'company_name')
    def _check_method_of_delivery(self):
        """
        Constraint to ensure that the selected method of delivery is active.
        """
        for record in self:
            if record.delivery_method and not record.delivery_method.active:
                raise ValidationError(
                    f"The selected method of delivery '{record.delivery_method.name}' is inactive and cannot be used."
                )


    def _fetch_union_model_domain(self):
        account_id = self.env.context.get('default_account_id')
        domain = []
        if account_id:
            domain = [
            ('account_id', '=', account_id),
            ('email', '!=', False)
        ]
        return domain

    @api.model
    def create(self, vals):
        # do not want to show the warning after creating a default route
        vals['show_warning'] = False
        record = super(CGSRoutingDefault, self).create(vals)
        self.env['cgs.routing.audit.logs'].log_creation(record)
        record._store_new_emails()
        return record

    def write(self, vals):
        """
        Track changes to specific fields by logging old and new values,
        storing new email addresses, and calling the parent write method to save the changes.
        """

        # Since _store_new_emails modifies the to_recipients_id field by linking the recipients again,
        # That is causing updates when other fields are modified.
        update_recipients = 'to_recipients_id', 'cc_recipients_id'  in vals

        result = super(CGSRoutingDefault, self).write(vals)

        if update_recipients:
            # Passing a flag to prevent redundant logging of changes to the 'to_recipients_id' field.
            # The 'to_recipients_id' is first updated by the write method, and then it is updated again
            # by _store_new_emails. By passing update_only=True, we prevent logging these redundant updates.
            self._store_new_emails(update_only=True)

        return result


    def _store_new_emails(self, update_only=False):
        if self.env.context.get("_store_new_emails"):
            return

        def _process_recipients(recipients, account_id):
            updated_recipients = []

            for recipient in recipients:
                # Find or create the email in the mailing list
                existing_email = recipient.copy_to_mailing_list()

                # Update the Many2many field
                updated_recipients.append(Command.unlink(recipient.id))
                updated_recipients.append(Command.link(existing_email.id))

            return updated_recipients

        for record in self:
            account_id = record.account_id.id
            # Process to_recipients_id
            if record.to_recipients_id:
                updated_to_recipients = _process_recipients(record.to_recipients_id, account_id)
                if updated_to_recipients and not update_only:
                    record.with_context(_store_new_emails=True).write({
                        'to_recipients_id': updated_to_recipients
                    })

            # Process cc_recipients_id
            if record.cc_recipients_id:
                updated_cc_recipients = _process_recipients(record.cc_recipients_id, account_id)
                if updated_cc_recipients and not update_only:
                    record.with_context(_store_new_emails=True).write({
                        'cc_recipients_id': updated_cc_recipients
                    })


    def _get_primary_and_recipients(self, account_id,current_routing_type):
        """Return primary contact + list of recipient contacts."""
        other_contacts = self._find_relevant_contacts(account_id,current_routing_type)
        primary_contact = other_contacts[0] if other_contacts else self._get_first_primary_contact(account_id)
        recipient_contacts = other_contacts if other_contacts else [primary_contact] if primary_contact else []

        return primary_contact, recipient_contacts


    def _prepare_mailing_list(self, account_id, recipient_contacts):
        """Return: mailinglist_ids set, emails list."""
        mailinglist_model = self.env['cgs.routing.rule.mailinglist']

        # Fetch existing mailing list entries
        existing_emails = {
            rec['email']: rec['id']
            for rec in mailinglist_model.search_read(
                [('account_id', '=', account_id)], ['email', 'id']
            )
        }

        mailinglist_ids = set()
        emails = []

        for contact in recipient_contacts:
            if not contact.email:
                continue

            email_id = existing_emails.get(contact.email)
            if not email_id:  # create new
                new_email = mailinglist_model.create({
                    'account_id': account_id,
                    'email': contact.email,
                })
                email_id = new_email.id
                existing_emails[contact.email] = email_id

            mailinglist_ids.add(-email_id)
            emails.append(contact.email)

        return mailinglist_ids, emails



    def _build_base_routing_payload(self, primary_contact, mailinglist_ids, emails,current_routing_type):
        """Return base payload common to all routing creations."""
        return {
            'routing_type': current_routing_type,
            'title': primary_contact.function or "",
            'firstname': primary_contact.first_name or "",
            'lastname': primary_contact.last_name or "",
            'address1': primary_contact.street or "",
            'address2': primary_contact.street2 or "",
            'city': primary_contact.city or "",
            'state': primary_contact.state_id.id or "",
            'zip': primary_contact.zip or "",
            'country': primary_contact.country_id.id or "",
            'company_name': primary_contact.name or "",
            'to_recipients_id': [(6, 0, list(mailinglist_ids))],
            'to_recipients_email': ', '.join(emails),
        }


    def _add_delivery_settings(self, payload, account_id, current_routing_type):
        """Attach delivery + pdf/csv sort defaults (no hardcode)."""
        payload.update({
            'account_id':account_id,
            'delivery_method': self._get_default_method_of_delivery(),
            'delivery_options': [(6, 0, self._get_default_delivery_option_ids())],
            'pdf_csv_sort_default': self._get_default_pdf_csv_sort(current_routing_type),
        })
        return payload
    
    def _get_default_delivery_option_ids(self):
        """Return default delivery option IDs exactly like the field default."""
        default_option = self.env.ref(
            "cgs_rules_engine.delivery_option_pdf",
            raise_if_not_found=False
        )
        return [default_option.id] if default_option else []


    def _get_default_pdf_csv_sort(self,current_routing_type):
        """Return the same PDF/CSV default used by field default()."""
        routing_type = current_routing_type
        return 'entity' if routing_type == INVOICES_ROUTING_TYPE else False

    def _get_default_method_of_delivery(self):
        """Always return EMAIL as default delivery method."""
        try:
            email_method = self.env.ref(
                "cgs_rules_engine.delivery_method_email",
                raise_if_not_found=False
            )
            return email_method.id if email_method else False
        except Exception:
            return False

    def _ensure_default_routing_exists(self, account_id,routing_type=None,force_delivery_options=False):
        """Ensure default routing exists (NO delivery settings)."""
        current_routing_type = routing_type or self.env.context.get('routing_type')
        existing_default_route = self.search([
            ('account_id', '=', account_id),
            ('routing_type', '=', current_routing_type)
        ], limit=1)

        if existing_default_route:
            _logger.info(f"Default routing already exists for account {account_id}.")
            return existing_default_route

        primary_contact, recipient_contacts = self._get_primary_and_recipients(account_id,current_routing_type)

        if not primary_contact:
            _logger.warning(f"No primary contact found for account {account_id}.")
            return self.browse()

        mailinglist_ids, emails = self._prepare_mailing_list(account_id, recipient_contacts)
        payload = self._build_base_routing_payload(primary_contact, mailinglist_ids, emails, current_routing_type)
        if force_delivery_options or current_routing_type == INVOICES_ROUTING_TYPE:
            # add default delivery + pdf/csv sort settings
            payload = self._add_delivery_settings(payload,account_id,current_routing_type)
        return self.create(payload)




