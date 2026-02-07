from odoo import Command, models


class CgsFilingInfo(models.Model):
    _inherit = "cgs.filing.info"


    def _set_entity_responsible_party_contact(self):
        """Set entity responsible party contact using the old values from cgs.filing.info.responsible_party

        This method should be used just for migration purposes.
        """
        ein_contacts = self.env["res.partner"]
        ein_category = self.env.ref("cgs.ein").id
        for record in self:
            # Get entity from order
            entity = record.order_id.entity_id
            # No process same entity twice.
            if entity.responsible_party_contact_id:
                continue
            # Get account primary contact
            account_primary_contact = entity.account_id._get_primary_contacts()[:1]
            if not account_primary_contact:
                continue
            if not record.responsible_party or account_primary_contact.name == record.responsible_party:
                entity.responsible_party_contact_id = account_primary_contact
                ein_contacts += account_primary_contact
            elif record.responsible_party:
                ein_contact = self._create_ein_contact(
                    account_primary_contact, record.responsible_party, ein_category
                )
                entity.responsible_party_contact_id = ein_contact
        if ein_contacts:
            ein_contacts.set_category_id(ein_category)


    def _create_ein_contact(self, account_primary_contact, responsible_party, ein_category):
        """Helper to create a new responsible party contact.

        This method should be used just for migration purposes.
        """
        new_contact = self.env["res.partner"].with_context(_partners_skip_fields_sync=True).create({
            'parent_id': account_primary_contact.parent_id.id,
            'company_id': account_primary_contact.company_id.id,
            'cgs_type': 'contact',
            'name': responsible_party,
            'display_name': responsible_party,
            'category_id': [Command.link(ein_category)],
            'is_company': False,
            'street': account_primary_contact.street,
            'street2': account_primary_contact.street2,
            'city': account_primary_contact.city,
            'state_id': account_primary_contact.state_id.id,
            'zip': account_primary_contact.zip,
            'country_id': account_primary_contact.country_id.id,
            'phone': account_primary_contact.phone,
            'mobile': account_primary_contact.mobile
        })
        return new_contact