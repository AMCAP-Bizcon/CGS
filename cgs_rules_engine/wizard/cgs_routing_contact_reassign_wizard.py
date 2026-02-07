from odoo import models, fields, api , Command
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)


class ContactReassignWizard(models.TransientModel):
    _name = 'cgs.routing.contact.reassign.wizard'
    _description = 'Contact Reassign Wizard'

    email = fields.Char(string="Email", readonly=True)
    email_display = fields.Char(string="Email", readonly=True)
    account_id = fields.Many2one('res.partner', string="Account", readonly=True)
    reassign_to = fields.Many2one(
        'cgs.routing.rule.union',
        string="Reassign to",
        domain="[('email', '!=', email), ('account_id', '=', account_id)]",
        required=True
    )

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        active_id = self.env.context.get('active_id')
        _logger.info(f"ReassignWizard active_id: {active_id}")

        if not active_id:
            raise ValidationError("No active record found in the context.")

        contact = self.env['cgs.routing.rule.mailinglist'].browse(active_id)
        if not contact:
            raise ValidationError("The selected recipient does not exist.")
        
        email = contact.email
        first_name = contact.first_name
        last_name = contact.last_name
        company_name = contact.company_name
        is_company = contact.is_company

        if is_company:
            name = f"{email} | {company_name or ''} " if company_name else email

        else:
            full_name = ' '.join(filter(None, [first_name, last_name]))
            name = f"{email} | {full_name}" if full_name else email

        res.update({
            'email': email,
            'email_display': name,
            'account_id': contact.account_id.id,
        })
        return res

    def log_reassign(self, account_id, routing_type, current_recipient, reassign_to_user, affected_rules,
                     is_current_id_in_default_routing, is_current_id_in_cc_default_routing):
        """Log the reassignment operation in the audit logs."""
        affected_rules_str = ', '.join(affected_rules.mapped('name'))
        is_default_affected = "Yes" if is_current_id_in_default_routing or is_current_id_in_cc_default_routing else "No"
        log_message = (
            f"User: <b>{current_recipient.email}</b> is reassigned to <b>{reassign_to_user.email}</b> <br/>"
            f"Affected Rule(s): {affected_rules_str} <br />"
            f"Default Routing Affected: {is_default_affected}"
        )
        self.env['cgs.routing.audit.logs'].create({
            'account_id': account_id,
            'routing_type': routing_type,
            'model': 'CGS Routing Rules',
            'record_name': 'Contact Re-assignment',
            'action_type': 'update',
            'message': log_message,
        })

    def action_reassign(self):
        """Replace the old email with the selected new email and update relationships."""
        self.ensure_one()

        routing_type = self.env.context.get('default_routing_type')
        account_id = self.account_id.id

        if not self.reassign_to:
            raise ValidationError("Please select a user to reassign to.")

        current_recipient = self.env['cgs.routing.rule.mailinglist'].browse(self.env.context.get('active_id'))
        if not current_recipient or not current_recipient.exists():
            raise ValidationError("The selected recipient record was not found.")

        reassign_to_user = self.reassign_to

        reassign_ml = reassign_to_user.copy_to_mailing_list()

        current_id = -current_recipient.id
        reassign_id = reassign_ml.id

        # Identify affected rules
        affected_rules = self.env['cgs.routing.rules'].search([
            ('account_id', '=', account_id),
            ('routing_type', '=', routing_type),
            '|',
            ('to_recipients', 'in', current_id),
            ('cc_recipients', 'in', current_id)
        ])

        # Handle default routing
        default_routing = self.env['cgs.routing.default'].search([
            ('account_id', '=', account_id),
            ('routing_type', '=', routing_type)
        ], limit=1)

        is_current_id_in_default_routing = current_id in default_routing.to_recipients_id.ids
        is_current_id_in_cc_default_routing = current_id in default_routing.cc_recipients_id.ids

        if is_current_id_in_default_routing:
            default_routing.write({
                'to_recipients_id': [
                    Command.unlink(current_id),
                    Command.unlink(reassign_id),
                    Command.link(reassign_id)
                ]
            })

        if is_current_id_in_cc_default_routing:
            default_routing.write({
                'cc_recipients_id': [
                    Command.unlink(current_id),
                    Command.unlink(reassign_id),
                    Command.link(reassign_id)
                ]
            })

            # Reassign in routing rules: to_recipients
        for rule in affected_rules:
            if current_id in rule.to_recipients.ids:
                rule.write({
                    'to_recipients': [
                        Command.unlink(current_id),
                        Command.unlink(reassign_id),
                        Command.link(reassign_id)
                    ]
                })

            if current_id in rule.cc_recipients.ids:
                rule.write({
                    'cc_recipients': [
                        Command.unlink(current_id),
                        Command.unlink(reassign_id),
                        Command.link(reassign_id)
                    ]
                })

        # Log the reassignment
        self.log_reassign(
            account_id,
            routing_type,
            current_recipient,
            reassign_to_user,
            affected_rules,
            is_current_id_in_default_routing,
            is_current_id_in_cc_default_routing
        )
