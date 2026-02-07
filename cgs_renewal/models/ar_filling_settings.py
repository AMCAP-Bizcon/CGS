from odoo import models, fields, Command, api
from odoo.addons.cgs.const import (
    SUBSCRIPTION_AUTO_RENEW_SETTING,
    SUBSCRIPTION_MANUAL_RENEW_SETTING,
    SUBSCRIPTION_DISABLED,
    SUBSCRIPTION_INHERIT_PARENT_SETTING,
)
from odoo.addons.cgs_renewal.models.renewals_timing_settings import UNREACHABLE_DATE
from odoo.osv.expression import AND, FALSE_DOMAIN


class SaleOrder(models.Model):
    _inherit = 'sale.order'

class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    # TODO: Unsure if we need keep tracking on prev/next renewal, but would be helpful.
    #  Do we need a migration?
    ar_filing_id = fields.Many2one("sale.order.line", copy=False)
    ar_subscription_ids = fields.One2many("sale.order.line", "ar_filing_id")
    ar_filing_date = fields.Date(copy=False)
    ar_filing_error = fields.Boolean(copy=False)
    last_ar_filing_error_date = fields.Datetime(copy=False)
    # Needed to enable filter in sale orders
    active_ar_filing_error = fields.Boolean(
        compute="compute_active_ar_filing_error",
        search="search_active_ar_filing_error",
        copy=False,
    )

    def compute_active_ar_filing_error(self):
        for line in self:
            line.active_ar_filing_error = (
                line.ar_filing_error
                and line.is_active_subscription
                and not line.ar_filing_id
            )

    def search_active_ar_filing_error(self, operator, value):
        if operator not in ("=", "!="):
            return FALSE_DOMAIN
        if operator == "=" and value or operator == "!=" and not value:
            return [
                ("ar_filing_error", "=", True),
                ("is_active_subscription", "=", True),
                ("ar_filing_id", "=", False),
            ]
        else:
            return [
                "|",
                "|",
                "|",
                ("ar_filing_error", "=", False),
                ("is_active_subscription", "=", False),
                ("ar_filing_id", "!=", False),
            ]

    def get_subscriptions_need_ar_filing_date(
        self, additional_domain=None, offset=0, limit=None, order=None, count=False
    ):
        """Get the subscriptions that need ar filling dates.

        :param additional_domain: :ref:`A search domain <reference/orm/domains>`
                                   to add to search for subscriptions for renewal.

        Params from `model.search` method.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string
        :param bool count: if True, only counts and returns the number of matching records (default: False)

        :rtype: sale.order.line recordset if count=False else int
        :returns: at most ``limit`` records matching the search criteria.

        """
        base_domain = [
            ("is_active_subscription", "=", True),
            ("ar_filing_id", "=", False),
            ("ar_filing_date", "=", False),
            ("fulfillment_workflow_id.entity_unit_id.next_filing_date", "!=", False),
        ]
        ar_domain = self._get_ar_domain(exclude_filing=True)
        domain = AND([additional_domain or [], base_domain, ar_domain])
        return self.search(domain, offset=offset, limit=limit, order=order, count=count)

    def compute_ar_filing_date(self):
        """Compute next ar filling date."""
        # Singleton expected. Do not check it to avoid performance impact.
        ar_filing_date = self.account_id._get_ar_filing_date(self)
        if ar_filing_date:
            self.ar_filing_date = ar_filing_date

    def get_subscriptions_for_ar_filing(
        self,
        additional_domain=None,
        max_next_ar_filing_date=None,
        min_next_ar_filing_date=None,
        offset=0,
        limit=None,
        order=None,
        count=False,
        skip_errors=False,
        **kwargs,
    ):
        """Get the subscriptions that require ar filing.

        Interface for the renewals process.

        :param additional_domain: :ref:`A search domain <reference/orm/domains>`
                                   to add to search for subscriptions for renewal.
        :param date max_next_ar_filing_date: maximal ar filing date to pick up.
                                           (Default today)
        :param date min_next_ar_filing_date: minimal ar filing date to pick up.
                                           (Default 1st of the month from max_next_ar_filing_date)
        Params from `model.search` method.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string
        :param bool count: if True, only counts and returns the number of matching records (default: False)
        :param bool skip_errors: if True, subscriptions with error are excluded (default: False)
        :param dict kwargs: additional params.

        :rtype: sale.order.line recordset if count=False else int
        :returns: at most ``limit`` records matching the search criteria.

        """
        today = (
            fields.Date.to_date(max_next_ar_filing_date)
            if max_next_ar_filing_date
            else fields.Date.today()
        )
        min_next_filing_date = min_next_ar_filing_date or fields.Date.add(today, day=1)
        # Use default ar filing date range if there is no custom ar filing date conditions.
        additional_domain = additional_domain or []
        if not additional_domain or not any(
            "ar_filing_date" in l[0] for l in additional_domain
        ):
            additional_domain = AND(
                [
                    additional_domain,
                    [
                        ("ar_filing_date", ">=", min_next_filing_date),
                        ("ar_filing_date", "<=", today),
                    ],
                ]
            )
        base_domain = [
            ("is_active_subscription", "=", True),
            ("ar_filing_id", "=", False),
        ]
        if skip_errors:
            base_domain.append(("ar_filing_error", "=", False))
        domain = AND([additional_domain or [], base_domain])
        return self.search(domain, offset=offset, limit=limit, order=order, count=count)

    def create_ar_filing(self, order_default=None, line_default=None, **kwargs):
        """Create a new renewal quote.

        :param dict order_default: default values for renewal quote values.
        :param dict line_default: default values for renewal line values.
        :param any kwargs: dynamic parameters for extensions.

        :rtype: sale.order singleton recordset
        :returns: new renewal quote.
        """
        # Singleton expected. Do not check it to avoid performance impact.
        self = self.with_company(self.company_id)
        res = self._create_ar_filing_quote(order_default)
        self._create_ar_filing(res, line_default)
        return res

    def _create_ar_filing_quote(self, default=None):
        """Create new renewal quote.

        :param dict default: default values for renewal quote values.

        :rtype: sale.order singleton recordset
        :returns: new renewal quote."""
        # Singleton expected. Do not check it to avoid performance impact.
        new_renewal_values = self.account_id._prepare_ar_filing_quote(
            self, default=default
        )
        return self.env["sale.order"].create(new_renewal_values)

    def _create_ar_filing(self, quote, default=None):
        """Create new quote line.

        :param dict default: default values for renewal line values.

        :rtype: sale.order.line singleton recordset
        :returns: new renewal line.
        """
        # Singleton expected. Do not check it to avoid performance impact.
        ar_filing_product = self.account_id._get_ar_filing_product(self)
        return self._create_line(
            quote,
            product=ar_filing_product,
            default=self.account_id._prepare_ar_filing(self, quote, default),
        )

    def write(self, vals):
        # if any(f in vals for f in ("sub_renewal_default", "subscription_end_date")):
        #     vals["ar_filing_date"] = False
        #     self._reset_ar_filing_date(set_to_false=False)
        return super().write(vals)

    def _reset_ar_filing_date(self, set_to_false=True, trigger_recompute=True):
        if set_to_false:
            self.ar_filing_date = False
        if trigger_recompute:
            self.env.ref(
                "cgs_renewal.cgs_renewal_compute_ar_filing_date_schedule_action"
            )._trigger()

    def _is_ar(self):
        return (
            self.product_template_id in self.account_id._get_ar_filing_product()
            or super()._is_ar()
        )


class ResPartner(models.Model):
    _inherit = "res.partner"

    # TODO create a common method for next renewal date and ar filing date.
    def _get_ar_filing_date(self, subscription):
        """Get the date in which the subscription should be renewed.

        :param subscription: sale.order.line singleton recordset. Subscription to renew.

        :rtype: date
        :returns: next renewal date.
        """
        ref_date = subscription.fulfillment_workflow_id.entity_unit_id.next_filing_date
        if (
            not subscription.product_template_id.subscription_type
            or not ref_date
            or subscription.product_template_id
            not in subscription._get_ar_products(exclude_filing=True)
            or subscription.fulfillment_workflow_id.entity_unit_id.status != "active"
            or subscription.sub_renewal_default
            in (SUBSCRIPTION_MANUAL_RENEW_SETTING[0], SUBSCRIPTION_DISABLED[0])
            or (
                subscription.sub_renewal_default != SUBSCRIPTION_AUTO_RENEW_SETTING[0]
                and self.implied_sub_renewal_default
                != SUBSCRIPTION_AUTO_RENEW_SETTING[0]
            )
        ):
            # Use max date as identification for manual renewals
            return UNREACHABLE_DATE
        renewal_timing_property = self.implied_ar_filing_timing
        delta_args = {}
        if renewal_timing_property.value == "monthly":
            delta_args["months"] = 4
        elif renewal_timing_property.value == "quarterly":
            delta_args["month"] = fields.Date.start_of(ref_date, "quarter").month
            delta_args["months"] = 4
        else:  # if renewal_timing_property.value == "yearly":
            month = int(self.implied_yearly_renewal_month)
            delta_args["month"] = month
            if ref_date.month < month:
                # If the month is other than Jan, then we need
                # to ensure to use the period's starts year.
                delta_args["year"] = ref_date.year - 1
            delta_args["months"] = 3
        return fields.Date.subtract(ref_date, **delta_args).replace(
            day=1
        )  # renewals will be created 1st of each month by default.

    def _prepare_ar_filing_quote(self, subscription, default=None):
        res = self._prepare_renewal_quote(subscription, default=default)
        res.pop("subscription_start_type", None)
        res.pop("subscription_end_type", None)
        res.pop("subscription_start_date", None)
        res.pop("subscription_end_date", None)
        res.pop("auto_convert", None)
        # TODO: nget the right due date
        res["due_date"] = self._get_due_date(
            subscription.fulfillment_workflow_id.entity_unit_id.next_filing_date,
            is_filing=True,
        )
        res["validity_date"] = fields.Date.add(
            subscription.fulfillment_workflow_id.entity_unit_id.next_filing_date,
            months=6,
        )
        return res

    def _prepare_ar_filing(self, subscription, quote, default=None):
        """Get the extra values for the new ar filing line.

        :param subscription: sale.order.line singleton recordset. Subscription to filing.
        :param dict default: default values for renewal line values.

        :rtype: dict
        :returns: values for the new renewal line.
        """
        res = default or {}
        res.update(ar_subscription_ids=[Command.set(subscription.ids)])
        return res

    def _reset_subscriptions_ar_filing_date(
        self,
        properties,
        inherit_value=SUBSCRIPTION_INHERIT_PARENT_SETTING[1],
    ):
        """Reset the ar filing date on subscriptions from `self` accounts and
        sub accounts inheriting the setting.

        :param property_field_name: property field name.
        :param inherit_value: Value for inherited option.
        """
        impacted_accounts = self._get_inherited_accounts(
            properties, inherit_value=inherit_value
        )
        domain = [
            ("account_id", "in", impacted_accounts.ids),
            ("is_active_subscription", "=", True),
            ("ar_filing_id", "=", False),
            ("ar_filing_date", "!=", False),
        ]
        ar_domain = self.env["sale.order.line"]._get_ar_domain(exclude_filing=True)
        domain = AND([domain, ar_domain])
        self.env["sale.order.line"].search(domain)._reset_ar_filing_date()

    def write(self, vals):
        res = super().write(vals)
        # Note: check if the renewal timing setting is changed, then reset the
        #  active subscriptions next renewal date.
        props = []
        if vals.get("yearly_renewal_month"):
            props.append(("yearly_renewal_month", SUBSCRIPTION_INHERIT_PARENT_SETTING[0]))
        if vals.get("ar_filing_timing_id"):
            props.append(("ar_filing_timing_id", None))
        if vals.get("sub_renewal_default"):
            props.append(("sub_renewal_default", SUBSCRIPTION_INHERIT_PARENT_SETTING[0]))
        if props:
            self._reset_subscriptions_ar_filing_date(props)
        return res


class ResCompany(models.Model):
    _inherit = "res.company"

    def write(self, vals):
        res = super().write(vals)
        # Note: check if the renewal timing setting is changed, then reset the
        #  active subscriptions next renewal date.
        props = []
        if vals.get("yearly_renewal_month"):
            props.append(("yearly_renewal_month", SUBSCRIPTION_INHERIT_PARENT_SETTING[0]))
        if vals.get("ar_filing_timing_id"):
            props.append(("ar_filing_timing_id", None))
        if vals.get("sub_renewal_default"):
            props.append(("sub_renewal_default", SUBSCRIPTION_INHERIT_PARENT_SETTING[0]))
        if props:
            main_accounts = self.sudo()._get_inherited_accounts(props)
            main_accounts._reset_subscriptions_ar_filing_date(props)
        return res


class CgsEntityUnit(models.Model):
    _inherit = "cgs.entity.unit"

    def write(self, vals):
        res = super().write(vals)
        if vals.get("next_filing_date") or vals.get("status"):
            self._reset_ar_filing_date()
        return res

    def _reset_ar_filing_date(self):
        domain = [
            ("fulfillment_workflow_id.entity_unit_id", "in", self.ids),
            ("is_active_subscription", "=", True),
            ("ar_filing_id", "=", False),
            ("ar_filing_date", "!=", False),
        ]
        ar_domain = self.env["sale.order.line"]._get_ar_domain(exclude_filing=True)
        domain = AND([domain, ar_domain])
        self.env["sale.order.line"].search(domain)._reset_ar_filing_date()

class AccountMove(models.Model):
    _inherit = 'account.move'

    @api.constrains("payment_state")
    def check_payment_state(self):
        invoice = self.filtered_domain([('move_type', '=', 'out_invoice'), ('payment_state', '=', 'paid')])
        if invoice:
            sale_lines = invoice.invoice_line_ids.sale_line_ids.filtered_domain(
                [('fulfillment_workflow_id', '!=', False)])
            action_req_reason = self.env.ref('cgs_fulfillment.AR_reason_need_review')
            payment_req_reason = self.env.ref('cgs_fulfillment.AR_reason_payment_req')
            for line in sale_lines:
                if line.account_id._get_ar_filing_product() == line.product_template_id and line.fulfillment_workflow_id.action_required_reason_id == payment_req_reason:
                    line.fulfillment_workflow_id.write({'action_required_reason_id': action_req_reason.id})
