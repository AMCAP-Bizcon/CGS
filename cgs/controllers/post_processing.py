from odoo import http, fields
from odoo.http import request
from datetime import timedelta
from odoo.addons.payment.controllers.post_processing import PaymentPostProcessing as OriginalPaymentPostProcessing


class PaymentPostProcessing(OriginalPaymentPostProcessing):

    @http.route()
    def display_status(self, **kwargs):
        res = super().display_status(**kwargs)
        # We retrieve the company_id from the payment transaction and passed into the rendering context, ensuring that
        # the payment_status page displays the correct company logo and branding.
        if res:
            limit_date = fields.Datetime.now() - timedelta(days=1)
            monitored_c = (
                request.env["payment.transaction"]
                .sudo()
                .search(
                    [
                        ("id", "in", self.get_monitored_transaction_ids()),
                        ("last_state_change", ">=", limit_date),
                    ]
                )
            ).company_id
            if len(monitored_c) == 1:
                res.qcontext.update(res_company=monitored_c)
        return res
