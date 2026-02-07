import logging
import re

from odoo import models, fields, api, tools
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)
from .cgs_routing_constants import SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE


class ContactMailingListReport(models.Model):
    _name = "cgs.routing.rule.union"
    _description = "Contact Mailing List Report"
    _auto = False
    _rec_name = "email"

    email = fields.Char("Email", required=True)
    account_id = fields.Many2one('res.partner', string="Account")

    first_name = fields.Char("First Name")
    last_name = fields.Char("Last Name")
    is_company = fields.Boolean("Company/Department")
    company_name = fields.Char("Name")

    emp_name = fields.Char(string="Name", compute="_compute_name")
    is_galaxy_contact = fields.Boolean(
        string="Is Galaxy Contact",
        help="True if the contact originates from res.partner (Galaxy), False if created in routing rules"
    )
    to_count = fields.Integer(string="To Count", compute="_compute_to_cc_counts")
    cc_count = fields.Integer(string="Cc Count", compute="_compute_to_cc_counts")

    @api.depends('first_name', 'last_name', 'company_name', 'is_company')
    def _compute_name(self):
        """Compute Name for contacts."""
        for record in self:
            if record.is_company:
                emp_name = record.company_name
            else:
                full_name = ' '.join(filter(None, [record.first_name, record.last_name]))
                emp_name = full_name

            record.emp_name = emp_name


    @api.model
    def default_get(self, field_list):
        """Override to auto-populate email from context"""
        res = super(ContactMailingListReport, self).default_get(field_list)

        # Check for typed email in context (passed from many2many_tags widget)
        typed_email = self.env.context.get('default_name') or self.env.context.get('name')
        account_id = self.env.context.get('default_account_id')

        if typed_email:
            res['email'] = typed_email

        return res

    def _compute_to_cc_counts(self):
        """Compute 'To' and 'Cc' counts for mailing list contacts."""
        routing_rule_model = self.env['cgs.routing.rules']
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)

        for record in self:
            if record.id < 0:  # From mailing list (negative ID)
                mailinglist_id = record.id
                account_id = record.account_id.id

                # Compute To Count
                to_count = routing_rule_model.search_count([
                    ('account_id', '=', account_id),
                    ('routing_type', '=', routing_type),
                    ('to_recipients', '=', mailinglist_id)
                ])

                # Check if the contact is in the default "To" recipients
                is_in_default_to = bool( self.env['cgs.routing.default'].search_count([
                    ('to_recipients_id', '=', mailinglist_id)
                ])
                )

                record.to_count = to_count + (1 if is_in_default_to else 0)

                # Compute Cc Count
                cc_count = routing_rule_model.search_count([
                    ('account_id', '=', account_id),
                    ('routing_type', '=', routing_type),
                    ('cc_recipients', '=', mailinglist_id)
                ])
                is_in_default_cc = bool(self.env['cgs.routing.default'].search_count([
                    ('cc_recipients_id', '=', mailinglist_id)
                ])
                )

                record.cc_count = cc_count + (1 if is_in_default_cc else 0)
            else:  # From res.partner
                record.to_count = 0
                record.cc_count = 0


    def _from_clause(self, from_clause=''):
        """Custom FROM clause to include both res.partner and cgs.routing.rule.mailinglist"""
        return f"""
            res_partner rp
            LEFT JOIN cgs_routing_rule_mailinglist ml ON rp.id = ml.account_id
            {from_clause}
        """

    def _query(self):
        """SQL Query for the View"""
        return f"""
            SELECT DISTINCT
                rp.id, 
                rp.email AS email,
                rp.parent_id AS account_id,  -- Account ID from res.partner
                rp.first_name AS first_name,
                rp.last_name AS last_name,
                rp.is_company AS is_company,
                rp.name AS company_name,
                TRUE AS is_galaxy_contact
            FROM res_partner rp
            WHERE rp.cgs_type = 'contact'
              AND rp.email IS NOT NULL
              AND rp.email NOT IN (
                    SELECT ml.email
                    FROM cgs_routing_rule_mailinglist ml
                    WHERE ml.email IS NOT NULL
              )

            UNION

            SELECT 
               ml.id * -1 AS id,  -- Use negative ID for differentiation
               ml.email AS email,
               ml.account_id AS account_id,  -- Account ID from cgs.routing.rule.mailinglist
               ml.first_name,
               ml.last_name,
               ml.is_company,
               ml.company_name,
               CASE 
                WHEN EXISTS (
                    SELECT 1 FROM res_partner rp
                    WHERE rp.email = ml.email
                    AND rp.cgs_type = 'contact'
                    AND rp.parent_id = ml.account_id
                )
                THEN TRUE
                ELSE FALSE
            END AS is_galaxy_contact
            FROM cgs_routing_rule_mailinglist ml
            WHERE ml.email IS NOT NULL
        """

    def init(self):
        """Create the SQL View"""
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(f"""
            CREATE or REPLACE VIEW {self._table} AS ({self._query()})
        """)

    @api.model
    def create(self, vals):
        #account_id is a required field in mailing list , so passing the account_id as context
        vals.setdefault('account_id', self.env.context.get('default_account_id'))
        if not vals.get('account_id'):
            raise ValidationError(
                "Please use 'Save & Close' Button when creating a contact. "
            "Currently only one contact can be added at a time."
            )
        mailinglist_model = self.env['cgs.routing.rule.mailinglist']
        existing_email = mailinglist_model.create(vals)

        # Create an audit log entry
        self.env['cgs.routing.audit.logs'].log_creation(existing_email)

        return self.browse(-existing_email.id)

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        """Bypassing import of to_recepients and cc_recepients using name_search"""
        if self.env.context.get('import_file', False) and "|" in name:
            xmlid, name = name.split("|", 1)
            if '.' not in xmlid:
                xmlid = "%s.%s" % (self._context.get('_import_current_module', ''), xmlid)
            account_id = self.env["ir.fields.converter"]._xmlid_to_record_id(xmlid, self.env["res.partner"])
        else:
            account_id = self.env.context.get('default_account_id')

        args = args or []

        if account_id:
            args.append(('account_id', '=', account_id))

        results = super(ContactMailingListReport, self).name_search(name, args, operator, limit)

        if self.env.context.get('import_file', False) and name:
            if not results:
                email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
                if not re.match(email_regex, name):
                    raise ValidationError(f"Invalid email address: {name}")

                new_record = self.create({'email': name, 'account_id': account_id})
                return [(new_record.id, new_record.email)]
        return results

    @api.model
    def _name_search(self, name='', args=None, operator='ilike', limit=100, name_get_uid=None):
        """Core search logic used by widgets."""
        print(f"in _name_search_ {name}")
        args = args or []
        if name:
            domain = [
                '|',  # email OR (company/individual)
                    ('email', operator, name),
                    '|',
                        '&', ('is_company', '=', True), ('company_name', operator, name),
                        '&', ('is_company', '=', False),
                            '|', ('first_name', operator, name), ('last_name', operator, name)
            ]
        else:
            domain = []

        return self._search(domain + args, limit=limit, access_rights_uid=name_get_uid)

    def open_edit_modal(self):
        """Open the edit contact modal"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Edit Record',
            'res_model': 'cgs.routing.rule.mailinglist',
            'res_id': -(self.id),
            'view_mode': 'form',
            'view_id': self.env.ref('cgs_rules_engine.view_cgs_routing_rule_mailing_list_form').id,
            'target': 'new',
        }

    def action_open_reassign_popup(self):
        self.ensure_one()
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)

        return {
            'type': 'ir.actions.act_window',
            'name': 'Contact: Reassign Email',
            'res_model': 'cgs.routing.contact.reassign.wizard',
            'view_mode': 'form',
            'target': 'new',
            'view_id': self.env.ref('cgs_rules_engine.view_cgs_contact_reassign_wizard_form').id,  # Ensure view exists
            'context': {
                'active_id': -(self.id),
                'default_email': self.email,
                'email': self.email,
                'account_id': self.account_id.id,
                'default_account_id': self.account_id.id,
                'default_routing_type': routing_type
            },
        }

    def log_deleted_contacts(self, log_records):
        """Logs deleted contacts and affected rules."""

        # Fetch emails of the deleted contacts
        deleted_emails = self.env['cgs.routing.rule.mailinglist'].browse(log_records['mailing_list_ids']).mapped(
            'email')

        # Get names of affected rules
        affected_rules_names = ', '.join(log_records['affected_rules'].mapped('name'))
        is_default_affected = "Yes" if log_records['is_default'] else "No"

        log_records['log_message'] = log_records.get('log_message') or (
            f"The following contact(s) are deleted: {', '.join(deleted_emails)}<br/>"
            f"Affected Rule(s): {affected_rules_names} <br/>"
            f"Default Routing Affected: {is_default_affected}"
        )

        # Create log entry
        self.env['cgs.routing.audit.logs'].create({
            'account_id': log_records['account_id'],
            'routing_type': log_records['routing_type'],
            'model': 'CGS Routing Rules',
            'record_name': 'Contact Deleted',
            'action_type': 'delete',
            'message': log_records['log_message']
        })

    def _validate_restricted_rule(self, rules, routing_type, account_id):

        # Validate invalid rules
        restricted_rules = rules.filtered(lambda r:
                                          r.account_id.id == account_id and
                                          r.routing_type == routing_type and
                                          not r.to_recipients and
                                          not r.cc_recipients
                                          )

        if restricted_rules:
            error_message = (
                f"The contact with email(s) '{', '.join(self.mapped('email'))}' "
                f"cannot be deleted because deleting it would leave both 'To' and 'CC' recipients empty for rule(s): "
                f"{', '.join(restricted_rules.mapped('name'))}"
            )
            raise ValidationError(error_message)

    def _validate_res_partner_deletion(self):
        """Validate res.partner contacts for deletion."""
        res_partner_emails = res_partner_ids = [record.email for record in self if record.id > 0]
        if res_partner_emails:
            raise ValidationError(
                f"The following contact(s) cannot be deleted as they are part of Galaxy contacts: "
                f"{', '.join(res_partner_emails)}"
            )

    def _validate_other_routing_type(self, current_routing_type, ids):

        # Check if the contact is part of any rules in the other routing type
        other_routing_type = GOV_DOCS_ROUTING_TYPE if current_routing_type == SOP_ROUTING_TYPE else SOP_ROUTING_TYPE

        self.env.cr.execute("""
                                    SELECT DISTINCT ml.email
                                    FROM cgs_routing_rule_mailinglist ml
                                    JOIN cgs_to_recipients_rel tr ON -tr.id = ml.id
                                    JOIN cgs_routing_rules rr ON rr.id = tr.rule_id
                                    WHERE tr.id IN %s
                                    AND rr.routing_type = %s
                                    UNION
                                    SELECT DISTINCT ml.email
                                    FROM cgs_routing_rule_mailinglist ml
                                    JOIN cgs_cc_recipients_rel cr ON -cr.id = ml.id
                                    JOIN cgs_routing_rules rr ON rr.id = cr.rule_id
                                    WHERE cr.id IN %s
                                    AND rr.routing_type = %s
                                """, (tuple(ids), other_routing_type, tuple(ids), other_routing_type))

        govdocs_emails = [row[0] for row in self.env.cr.fetchall()]

        if govdocs_emails:
            error_message = (
                f"The following email(s) cannot be deleted as they are a part of ({other_routing_type}): "
                f"{', '.join(govdocs_emails)}"
            )
            raise ValidationError(error_message)

    def _commit_transaction(self):
        """Commit the transaction explicitly."""
        self.env.cr.commit()

    def _validate_default_routing(self, account_id):

        default_contact = self.env['cgs.routing.default'].search([
            ('account_id', '=', account_id),
            ('to_recipients_id', '=', False),
            ('cc_recipients_id', '=', False)
        ])

        # check here
        if default_contact:

            error_message = (
                f"The contact defined in the default routing rule cannot be removed, only replaced."
            )
            raise ValidationError(error_message)

    def unlink(self):
        mailing_list_ids = [-record.id for record in self if record.id < 0]

        # Collect res.partner contacts (positive IDs)
        self._validate_res_partner_deletion()
        ids = [record.id for record in self if record.id < 0]

        routing_type = self.env.context.get('default_routing_type')
        account_id = self.account_id.id

        affected_rules = self.env['cgs.routing.rules'].search([
            ('account_id', '=', account_id),
            ('routing_type', '=', routing_type),
            '|',
            ('to_recipients', 'in', ids),
            ('cc_recipients', 'in', ids)
        ])

        # Delete mappings
        self.env.cr.execute("""
            DELETE FROM cgs_to_recipients_rel 
            WHERE id IN %s
            AND rule_id IN (
            SELECT id
            FROM cgs_routing_rules
            WHERE account_id = %s and routing_type = %s 
            )
        """, (tuple(ids), account_id, routing_type))

        self.env.cr.execute("""
            DELETE FROM cgs_cc_recipients_rel 
            WHERE id IN %s
            AND rule_id IN (
            SELECT id
            FROM cgs_routing_rules
            WHERE account_id = %s and routing_type = %s 
            )
        """, (tuple(ids), account_id, routing_type))

        # Fetch affected rules and validate restricted rules
        self._validate_restricted_rule(affected_rules, routing_type, account_id)

        # Check & log the default routing is affected by delete
        default_contact = self.env['cgs.routing.default'].search([
            ('account_id', '=', account_id),
            '|',
            ('to_recipients_id', 'in', ids),
            ('cc_recipients_id', 'in', ids)
        ])

        log_records = {
            "mailing_list_ids": mailing_list_ids,
            "affected_rules": affected_rules,
            "account_id": account_id,
            "routing_type": routing_type,
            "is_default": bool(default_contact),
        }

        log_message = (
            f"The following contact(s) are removed: {', '.join(self.mapped('email'))}<br/>"
            f"from Rules: {', '.join(affected_rules.mapped('name'))} <br/>"
        )
        log_records["log_message"] = log_message
        self.log_deleted_contacts(log_records)

        # commit the audit log and Rules deletion
        self._commit_transaction()

        # Check if the contact is part of any rules in the other routing type
        self._validate_other_routing_type(routing_type, ids)

        self.env.cr.execute("""
                        DELETE FROM cgs_default_to_recipients_rel 
                        WHERE id IN %s
                    """, (tuple(ids),))  # deletion for default recipients

        self.env.cr.execute("""
                        DELETE FROM cgs_default_cc_recipients_rel 
                        WHERE id IN %s
                    """, (tuple(ids),))  # deletion for default recipients


        self._validate_default_routing(account_id)

        log_records["log_message"] = ''

        # Log deleted contacts and affected rules
        self.log_deleted_contacts(log_records)

        mailing_lists = self.env['cgs.routing.rule.mailinglist'].browse(mailing_list_ids)
        mailing_lists.unlink();

        return


    def copy_to_mailing_list(self):

        # check if the user is already part of the mailing list
        if self.id < 0:
            return self

        mailinglist_model = self.env['cgs.routing.rule.mailinglist']

        first_name = self.first_name
        last_name = self.last_name
        is_company = self.is_company
        company_name = self.company_name

        created_ml = mailinglist_model.create({
            'account_id': self.account_id.id,
            'email': self.email,
            'first_name': first_name,
            'last_name': last_name,
            'is_company': is_company,
            'company_name': company_name,
        })

        # Return as a union record
        return self.browse(-created_ml.id)


    def name_get(self):
        result = []
        for record in self:
            email = record.email or ''
            if record.is_company:
                name = f"{email} | {record.company_name or ''} " if record.company_name else email
            else:
                full_name = ' '.join(filter(None, [record.first_name, record.last_name]))
                name = f"{email} | {full_name}" if full_name else email
            result.append((record.id, name))
        return result