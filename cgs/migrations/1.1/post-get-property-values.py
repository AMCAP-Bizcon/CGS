from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    Property = env["ir.property"].sudo()
    for company in env.companies.search([]):
        accounts = env["res.partner"].search(
            [("company_id", "=", company.id), ("cgs_type", "=", "account")]
        )
        property_billing_method_ids = Property.with_company(company)._get_multi(
            "property_billing_method_id", accounts._name, accounts.ids
        )
        property_ar_response_deadline_ids = Property.with_company(company)._get_multi(
            "property_ar_response_deadline_id", accounts._name, accounts.ids
        )
        property_ar_subscription_product_ids = Property.with_company(
            company
        )._get_multi("property_ar_subscription_product", accounts._name, accounts.ids)
        for account in accounts:
            values = {}
            property_billing_method_id = property_billing_method_ids.get(account.id)
            property_ar_response_deadline_id = property_ar_response_deadline_ids.get(
                account.id
            )
            property_ar_subscription_product = property_ar_subscription_product_ids.get(
                account.id
            )
            if property_billing_method_id:
                values.update(property_billing_method_id=property_billing_method_id)
            if property_ar_response_deadline_id:
                values.update(
                    property_ar_response_deadline_id=property_ar_response_deadline_id
                )
            if property_ar_subscription_product:
                values.update(
                    property_ar_subscription_product=property_ar_subscription_product
                )
            if values:
                account.write(values)

