from odoo import api, models, fields
from datetime import date


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def create_formation(self, data):
        print("form!")

        # TODO - verify account contact info should be same as orderer contact info
        # Create contact for account
        account_contact_data = self._transform_contact(data.orderedBy, True, False)
        account_contact = self.env['res.partner'].create(account_contact_data)

        # Create contact for orderer with account contact as parent
        orderer_contact_data = self._transform_contact(data.orderedBy, False, account_contact.id)
        orderer = self.env['res.partner'].create(orderer_contact_data)

        # Create account
        account = self.env['cgs.account'].create({
            'contact_id': account_contact.id
        })

        # Create Entity
        entity = self._transform_entity(data, account)

        # Create Governance
        self._transform_governance(data, account, entity)

        # Create Ownership
        self._transform_ownership(data, account, entity)

        # Create Order
        self._transform_order(data, account, orderer, entity)

    def _transform_contact(self, contact_data, is_company, parent_id):

        # TODO - the below lookups for country and state id's were taken from elsewhere
        # in Odoo source, need to verify Odoo ORM will cache these in someway as a DB hit
        # for almost completely static list is unnecessary
        country = self.env['res.country'].search([('code', '=', contact_data.country)], limit=1)
        print(country)
        state = self.env['res.country.state'].search(
            [('code', '=', contact_data.state), ('country_id', '=', country.id)])
        print(state)

        if is_company:
            name = contact_data.companyName
        else:
            name = contact_data.firstName + ' ' + contact_data.lastName

        return {
            'name': name,
            'email': contact_data.email,
            'function': contact_data.title,
            'phone': contact_data.phone,
            'parent_id': parent_id,
            'is_company': is_company,
            'street': contact_data.addressLine1,
            'street2': contact_data.addressLine2,
            'city': contact_data.city,
            'state_id': state.id,
            'zip': contact_data.zip,
            'country_id': country.id
        }

    def _transform_ownership(self, data, account, entity):
        classification = self.env['entity.ownership.classification'].create({
            'entity_id': entity.id,
            'type': 'preferred',
            'series_rights': 'Series',
            'shares_authorized': data.numIssuedShares,
            'par_value': data.parValue,
        })
        for owner in data.owners:
            contact_data = self._transform_contact(owner, False, account.contact_id.id)
            contact = self.env['res.partner'].create(contact_data)
            self.env['entity.ownership'].create({
                'classification_id': classification.id,
                'partner_id': contact.id,
                # TODO get date from API
                'date_issued': date.today(),
                'percentage': owner.ownershipPercent,
                'is_active': True
            })


    def _transform_governance(self, data, account, entity):
        # TODO handle managers and officers not just directors
        for governance in data.directors:
            contact_data = self._transform_contact(governance, False, account.contact_id.id)
            contact = self.env['res.partner'].create(contact_data)
            self.env['entity.governance'].create({
                'entity_id': entity.id,
                'partner_id': contact.id,
                'is_active': True,
                # TODO - just use title from contact?
                'title': governance.title,
                'title_type': 'director'
            })

    def _transform_entity(self, data, account):
        contact_data = self._transform_contact(data.entityAddress, True, account.id)
        # TODO determine if there is a valid scenario where data.entityName should be stored seperate from entityAddress.companyName
        contact_data.update({'name': data.entityName})
        contact = self.env['res.partner'].create(contact_data)
        entity = self.env['cgs.entity'].create({
            'contact_id': contact.id,
            'country_id': contact.country_id.id,
            'state_id': contact.state_id.id,
            'account_id': account.id,
            'type': data.entityType,
        })
        return entity

    def _transform_order(self, data, account, orderer, entity):
        order = self.env['sale.order'].create({
            'name': data.id,
            'user_id': self.env.uid,
            'partner_id': orderer.id,
            # 'partner_invoice_id': orderer.id,
            'pricelist_id': 1,
            'state': 'sale'
        })
        line = self.env['sale.order.line'].create({
            'product_id': 39,
            'order_id': order.id,
            'entity_id': entity.id,
            'country_id': entity.country_id.id,
            'state_id': entity.state_id.id,
        })
        fulfillment = self.env['cgs.fulfillment.workflow'].create({
            'name': entity.contact_id.name + ' - ' + line.name,

            'order_id': order.id,
            'order_line_id': line.id,
            # TODO avoid redundancy don't store entity and account on compliance
            'entity_id': entity.id,
            'account_id': account.id,
            # TODO build compliance assignment logic
            'specialist_id': self.env.uid
        })
        return order
