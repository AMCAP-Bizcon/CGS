from odoo import models
from odoo.exceptions import ValidationError


class CgsOrderSendWizard(models.TransientModel):
    _name = 'cgs.order.send.wizard'
    _inherit = 'cgs.order.action.base'
    _description = 'Order Send Wizard'

    def action_send_quotes(self):
        selected_orders = self.env['sale.order'].browse(
            self._context.get('active_ids', [])
        )

        self._validate_selections(selected_orders)
        show_confirm = False
        for order in selected_orders:
            if not order.partner_id.email:
                raise ValidationError(f'Unable to email quote: {order.name}  Contact: {order.partner_id.name} does not have email defined.'
                                      f'Please remove this quote from selections or define an email address for this contact.')
            if order.state == 'sent':
                show_confirm = True

        if show_confirm:
            view_id = self.env.ref('cgs.view_cgs_order_send_wizard_confirm').id
            return {
                'name': 'Warning',
                'view_mode': 'form',
                'view_type': 'form',
                'res_model': self._name,
                'res_id': self.id,
                'type': 'ir.actions.act_window',
                'target': 'new',
                'views': [[view_id, 'form']],
                'context': self._context
            }

        else:
            for order in selected_orders:
                self._send_quote(order)
            return {'type': 'ir.actions.act_window_close'}

    def action_send_quotes_post_confirm(self):
        selected_orders = self.env['sale.order'].browse(
            self._context.get('active_ids', [])
        )
        for order in selected_orders:
            self._send_quote(order)
        return {'type': 'ir.actions.act_window_close'}

    def _send_quote(self, quote):
        custom_layout = "mail.mail_notification_paynow"
        kwargs = dict(
            composition_mode="comment",
            email_layout_xmlid=custom_layout
        )
        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [
            i
            for i in map(int, config.get_param('cgs.scheduled_renewal_company_ids_for_all').split(','))
        ]
        if quote.company_id.id in company_ids_to_process and quote.auto_convert:
            kwargs["email_layout_xmlid"] = "cgs.mail_notification_paynow_all"
            # Note : Setting the subtype_id to `mt_note` to prevent the emails
            # from being sent to the followers of the object. This fixes an edge case where the billing contact and the
            # partner_id of the order share the same email which would result in a duplicate email.
            kwargs["subtype_id"] = self.env['ir.model.data']._xmlid_to_res_id('mail.mt_note')
        template_id = quote._find_mail_template()
        result = quote.with_context(force_send=True).message_post_with_template(
            template_id, **kwargs)
        quote.update({'state': 'sent', 'sale_order_sent': True})

