from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    renewal_product_id = fields.Many2one(
        "product.template", domain=[("subscription_type", "!=", "none")]
    )

    def get_renewal_product(self):
        """Get the Equivalent Product for Renewals.

        :rtype: Singleton product.template recordset
        :returns: Equivalent Product for Renewals, `self` by default.
        """
        # Singleton expected. Do not check it to avoid performance impact.
        if not self.subscription_type or self.subscription_type == "none":
            return self.browse()
        return self.renewal_product_id or self


class ResPartner(models.Model):
    _inherit = "res.partner"

    def _get_renewal_product(self, subscription) -> str:
        """Get the renewal product based on renewal settings.

        :param subscription: sale.order.line singleton recordset. Subscription to renew.

        :rtype: product.template singleton recordset.
        :returns: Renewal product.
        """
        # Singleton expected. Do not check it to avoid performance impact.
        return subscription.product_template_id.get_renewal_product()


    def _get_ar_filing_product(self, subscription=None):
        """Get the product for ar filing.

        :param subscription: sale.order.line singleton recordset. Subscription to renew.

        :rtype: product.template singleton recordset.
        :returns: AR Filing product.
        """
        return self.env.ref("cgs.product_template_managed_annual_report_filing_state_fee_only")
