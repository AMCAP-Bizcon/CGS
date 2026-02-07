from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.safe_eval import const_eval

class MailMessage(models.Model):
    _inherit = 'mail.message'

    email_to = fields.Text('To', help='Message recipients (emails)')
    email_cc = fields.Char('Cc', help='Carbon copy message recipients')

    def _get_message_format_fields(self):
        return super()._get_message_format_fields() + ["email_to", "email_cc"]

class MailMail(models.Model):
    _inherit = 'mail.mail'

    @api.model_create_multi
    def create(self, values_list):
        for vals in values_list:
            if isinstance(vals.get("email_to"), dict):
                # Hack: Handling the raw data in `email_to`.
                vals.update(vals["email_to"])
        res = super().create(values_list)
        for record in res:
            # Ensure the mail message gets the email_to
            if record.email_to and not record.mail_message_id.email_to:
                record.mail_message_id.email_to = record.email_to
                record.mail_message_id.email_cc = record.email_cc
        return res


class AccountMove(models.Model):
    _inherit = 'account.move'

    @property
    def is_routing_rule_enable(self):
        # This could be overridden to enable/disable the integration based in conditions like BUs, Invoice Status, etc.
        try:
            # Routing rules only apply to customer invoices, not vendor bills
            if self.move_type not in ('out_invoice', 'out_refund'):
                return False
            return bool(const_eval(self.env['ir.config_parameter'].sudo().get_param('cgs_rules_engine.invoice_email_integration_enable')))
        except (ValueError, SyntaxError):
            return False


    def get_routing_data(self):
        """
        Fetch routing rule data for this invoice based on account, bill group, invoice type, etc.
        Falls back to default routing if no matching rule is found.
        """
        self.ensure_one()

        account_id = self.partner_id.parent_id.id or self.partner_id.id
        bill_group_selection = self.bill_group_id or self.env['cgs.bill.group']
        invoice_type_selection = self.invoice_type_id or self.env['cgs.invoice.type']

        # TODO: Once we get a clarity on how to deal with jurisdiction, need to handle audit lines separately:  jurisdictions=self.invoice_line_ids.sale_line_id.fulfilliment_workflow_id.entity_unit_id.jurisdiction_id
        # For now Fetch jurisdiction recordset
        jurisdictions=self.env['res.country.state'].search([('name', 'in', self.invoice_line_ids.jurisdiction_id.mapped('name'))])

        matter_number_recordset = self.env['cgs.sale.order.matter.number.match'].browse(self.invoice_line_ids.order_id.ids).exists()

        # Call the existing routing engine to get matching rule
        routing_result = self.env['cgs.routing.custom.parameter.values'].get_matching_invoice_routing_rule(
            account_id=account_id,
            entity_selection=self.invoice_line_ids.sale_line_id.entity_id,
            jurisdiction_selection=jurisdictions,
            # TODO: For Future use-case
            custom_parameters=[],
            products_parameter_selection=self.invoice_line_ids.product_template_id,
            # TODO: Need clarification on this as Matter Number record is created for ordered for account.
            matter_number_parameter_selection=matter_number_recordset,
            # TODO: Should this be ordered_by or ordered_for?
            orderer_parameter_selection=self.invoice_line_ids.sale_line_id.order_id.ro_ordered_by_id,
            bill_group_selection=bill_group_selection,
            invoice_type_selection=invoice_type_selection,
        )
        delivery_method = routing_result.get("delivery_method", "").strip().lower()
        delivery_options = routing_result.get("delivery_options", [])

        if delivery_method != "email":
            raise UserError(
                "Email can be sent only if the Method of Delivery is set to 'Email'.\n"
                f"Current Method of Delivery: '{routing_result.get('delivery_method', 'Unknown')}'."
            )

        return {
            "csv": any("csv" in opt.lower() for opt in delivery_options),
            "pdf": any("pdf" in opt.lower() for opt in delivery_options),
            "email_to": ",".join(routing_result.get("to_recipients", [])),
            "email_cc": ",".join(routing_result.get("cc_recipients", [])),
            "delivery_method": routing_result.get("delivery_method", ""),
            "rule_name": routing_result.get("rule_name", ""),
        }

    def _prepare_invoice_email_context(self):
        """Override to use mt_comment when routing rules are enabled for portal visibility."""
        ctx = super()._prepare_invoice_email_context()
        if self.is_routing_rule_enable:
            # Use mt_comment so message is visible to portal users
            ctx["default_subtype_id"] = self.env.ref('mail.mt_comment').id
        return ctx

    def _notify_compute_recipients(self, message, msg_vals):
        """Override to handle email_to recipients for routing rules.

        When email_to is set (routing rules), we need to:
        1. Clear followers from recipients to prevent duplicate emails
        2. Add a placeholder recipient so the email flow continues to _notify_get_groups

        This allows us to use 'comment' mode (which preserves email layout/branding)
        while only sending to the routing rule recipients via email_to.
        """
        email_to = msg_vals.get('email_to') if msg_vals else message.email_to

        if email_to:
            # When email_to is set, skip the standard recipient computation (which includes followers)
            # and only use a placeholder that will be handled by _notify_get_groups
            return [{
                'id': False,  # Placeholder - no real partner
                'active': True,
                'share': True,
                'groups': [],
                'notif': 'email',
                'type': 'customer',
            }]

        # Standard behavior when no email_to (non-routing-rule emails)
        return super()._notify_compute_recipients(message, msg_vals)

    def _notify_get_groups(self, msg_vals=None):
        groups = super(AccountMove, self)._notify_get_groups(msg_vals=msg_vals)
        if msg_vals.get('email_to'):
            # Get the access_link from previous groups. See odoo/addons/account/models/account_move.py:3712
            access_link = None
            for group_name, _group_method, group_data in groups:
                if group_name == 'portal_customer':
                    group_data['has_button_access'] = True
                    access_link = group_data['button_access']['url']

            # Add a new group for raw emails added as recipients
            button_access = {'url': access_link} if access_link else {}
            recipient_group = (
                'additional_email_recipients',
                lambda pdata: not pdata.get('id'),  # Match placeholder (id=False) from _notify_compute_recipients (GALAXY-3923)
                {
                    # Store email_to/cc data in recipients list - will be handled by _notify_email_recipient_values
                    'recipients': [{'email_to': msg_vals.get('email_to'), 'email_cc': msg_vals.get('email_cc')}],
                    'has_button_access': True,
                    'button_access': button_access,
                    'notification_is_customer': True,
                }
            )
            groups.insert(0, recipient_group)
        return groups

    def _notify_email_recipient_values(self, recipient_ids):
        res = super()._notify_email_recipient_values(recipient_ids)
        if recipient_ids and isinstance(recipient_ids, (list, tuple)) and isinstance(recipient_ids[0], dict):
            # Hack: Pull out the raw data from `recipients` and add it to `email_to. This needs to be handled down the road.
            # This is needed to pass the info to mail records without bigger changes.
            return {
                'email_to': recipient_ids[0],
                'recipient_ids': []
            }
        return res

