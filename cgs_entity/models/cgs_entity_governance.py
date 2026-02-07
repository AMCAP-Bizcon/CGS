import logging

from odoo import models, fields, api
from odoo.addons.cgs_partner_integration.const import COMPANY

_logger = logging.getLogger(__name__)


class EntityGovernance(models.Model):
    _name = 'cgs.entity.governance'
    _description = 'Governance'
    _inherit = ['mail.activity.mixin', 'mail.thread']
    _check_company_auto = True
    _order = 'order_name desc'

    order_id = fields.Many2one('sale.order', required=True, ondelete='cascade', tracking=True)

    order_name = fields.Char(related='order_id.name', store=True)

    order_date = fields.Datetime(string='Order Date', related='order_id.date_order', store=True)

    company_id = fields.Many2one(related='order_id.company_id', string='Company', store=True, readonly=False)

    entity_id = fields.Many2one(related='order_id.entity_id', store=True)

    account_id = fields.Many2one(related='entity_id.account_id')

    partner_id = fields.Many2one('res.partner', string='Appointee', required=True, tracking=True,)

    address = fields.Char(compute='_compute_address_no_company', string='Address')

    name = fields.Char(related='partner_id.name')

    appointment_type = fields.Selection(selection=[
        ('director', 'Director'),
        ('manager', 'Manager'),
        ('member', 'Member'),
        ('officer', 'Officer'),
        ('managing_member', 'Managing Member')
    ], required=True, tracking=True)

    title = fields.Char(related='partner_id.function', string='Title', readonly=False)

    @api.depends('partner_id')
    def _compute_address_no_company(self):
        for gov in self:
            gov.address = gov.partner_id._display_address(without_company=True)
        return {}

    def update_governance(self, contacts):
        for contact in contacts:
            is_company = False
            if contact['type'] == COMPANY:
                is_company = True
                name = contact['companyName']
            else:
                name = contact['firstName']
                if 'middleName' in contact and contact['middleName'] != '':
                    name += ' ' + contact['middleName']
                if 'lastName' in contact and contact['lastName'] != '':
                    name += ' ' + contact['lastName']
            country = self.env['res.country'].search([('code', '=', contact['country'] if 'country' in contact else "")], limit=1)
            state = self.env['res.country.state'].search(
                [('code', '=', contact['state'] if 'state' in contact else ""), ('country_id', '=', country.id)])
            category_name = contact['contactType'][0] + contact['contactType'][1:].lower()
            find_category = self.env['res.partner.category'].search([('name', '=', category_name)], limit=1)
            if not find_category:
                category = self.env['res.partner.category'].create({
                    'name': category_name
                })
            else:
                category = find_category
            partner = self.env['res.partner'].search([('email', '=', contact['emailAddress']), ('cgs_type', '=', "appointee")])
            values = {
                'email': contact['emailAddress'] if 'emailAddress' in contact else "",
                'name': name,
                'zip': contact['zip'] if 'zip' in contact else "",
                'city': contact['city'] if 'city' in contact else "",
                'street': contact['address1'] if 'address1' in contact else "",
                'street2': contact['address2'] if 'address2' in contact else "",
                'state_id': state.id,
                'country_id': country.id,
                'first_name': contact['firstName'] if 'firstname' in contact else "",
                'last_name': contact['lastName'] if 'lastName' in contact else "",
                'is_company': is_company,
                'function': contact['title'] if 'title' in contact else "",
                'phone': contact['phoneNumber'] if 'phoneNumber' in contact else "",
                'category_id': category
            }
            partner.update(values)
            self.update({
                'appointment_type': contact['contactType'].lower() if 'contactType' in contact else ""
            })

    def add_historical_data(self):
        order = self.env["sale.order"].browse(self.env.context.get('default_order_id'))
        default_values = {'order_id': order.id}
        for record in self:
            record.copy(default_values)
        # re-open the entity info modal
        return order.action_details(is_confirm=True)
