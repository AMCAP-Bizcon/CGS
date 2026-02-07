from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import CRITERIA_ACCOUNT, \
    CRITERIA_CONTACT, \
    SEARCHABLE_PARTNER_FIELDS, \
    INACTIVE_PARTNER_WARNING, \
    INACTIVE_PARTNER_WARNING_TITLE, \
    show_pop_up, \
    SUFFIX_SELECTIONS, \
    ACCOUNT_DUPLICATION_WARNING


class Partner(models.Model):
    _inherit = 'res.partner'

    def _get_name(self):
        res = super()._get_name()
        if self._context.get('from_cgs_order_wizard_invoice_contacts'):
            if self.cc_available_on_contact:
                res += " - CC"
        return res

    def action_create_quote(self):
        if self.active:
            context = self._context.copy()

            if self.cgs_type == 'account':
                if self.child_ids and len(self.child_ids) == 1 and self.child_ids[0].cgs_type == 'contact':
                    default_contact = self.child_ids[0]
                    default_account = self

                else:
                    default_contact = None
                    default_account = self

            elif self.cgs_type == 'contact':
                default_contact = self
                default_account = self.parent_id

            context.update({
                'default_ordered_by_account_id': default_account.id,
                'default_ordered_for_id': default_account.id,
            })
            if default_contact:
                context.update({
                    'default_ordered_by_contact_id': default_contact.id,
                    'default_invoice_contact_ids': [default_contact.id],
                    'default_delivery_contact_ids': [default_contact.id]
                })

            view_id = self.env.ref('cgs_order_wizard.view_cgs_order_wizard').id
            return {
                'name': 'Quote Builder',
                'view_mode': 'form',
                'view_id': view_id,
                'view_type': 'form',
                'res_model': 'cgs.order.wizard',
                'type': 'ir.actions.act_window',
                'target': 'new',
                'context': context
            }

        else:
            return show_pop_up(
                self,
                INACTIVE_PARTNER_WARNING_TITLE,
                INACTIVE_PARTNER_WARNING + self.cgs_type.capitalize() + '.'
            )
