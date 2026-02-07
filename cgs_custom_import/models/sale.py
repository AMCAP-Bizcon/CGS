from odoo import models, api


class SaleOrder(models.Model):
    _inherit = "sale.order"

    @api.model
    def load(self, fields, data):
        """
        Loads data into the model while managing the recomputation state.

        This method overrides the base `load` function to provide custom behavior
        for handling recomputation of computed fields. It ensures that during the
        data loading process, recomputation can be temporarily disabled and then
        re-enabled, improving performance and avoiding unnecessary computations.
        """
        if self.env.context.get("__disable_recompute__"):
            res = super(SaleOrder, self.with_context(disable_recompute=True)).load(
                fields, data
            )
            to_compute = self.browse(res.get("ids"))
            if to_compute:
                self._enable_recompute(
                    {self._name: to_compute, "sale.order.line": to_compute.order_line}
                )
            return res
        return super().load(fields, data)


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    @api.model_create_multi
    def create(self, vals_list):
        # Ensure product_template_id is set for new records when auto-compute is disabled.
        # We need this because there are some validations depending on product_template_id.
        if self.env.context.get("disable_recompute"):
            for vals in vals_list:
                if vals.get("product_id") and not vals.get("product_template_id"):
                    product = self.env["product.product"].browse(vals["product_id"])
                    vals["product_template_id"] = product.product_tmpl_id.id
        return super().create(vals_list)
