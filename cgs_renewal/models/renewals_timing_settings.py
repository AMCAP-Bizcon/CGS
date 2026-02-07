import holidays

from odoo import fields, models
from odoo.addons.cgs.const import (
    SUBSCRIPTION_INHERIT_PARENT_SETTING,
    SUBSCRIPTION_AUTO_RENEW_SETTING,
    SUBSCRIPTION_MANUAL_RENEW_SETTING,
    SUBSCRIPTION_DISABLED,
)
from odoo.osv.expression import AND

# We are not using `date.max` because of an error in the Odoo group by
# Error: year 10000 is out of range.
UNREACHABLE_DATE = fields.Date.add(fields.Date.today(), year=9000, month=1, day=1)

# Valid values for implied_ar_response_deadline_id from
# odoo-dev/custom-addons/cgs/data/cgs_response_deadline_setting_data.xml
VALID_RESPONSE_DEADLINE_VALUES_MAP = {
    "7_business_days": 7,
    "10_business_days": 10,
    "15_business_days": 15,
    "20_business_days": 20,
    "25_business_days": 25,
}

WEEKDAY_SATURDAY = 5


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    next_renewal_date = fields.Date(copy=False)

    def get_subscriptions_for_renewal(
        self,
        additional_domain=None,
        max_next_renewal_date=None,
        min_next_renewal_date=None,
        **kwargs,
    ):
        today = (
            fields.Date.to_date(max_next_renewal_date)
            if max_next_renewal_date
            else fields.Date.today()
        )
        min_next_renewal_date = min_next_renewal_date or fields.Date.add(today, day=1)
        # Use default next renewal date range if there is no custom next renewal date conditions.
        additional_domain = additional_domain or []
        if not additional_domain or not any(
            "next_renewal_date" in l[0] for l in additional_domain
        ):
            additional_domain = AND(
                [
                    additional_domain,
                    [
                        ("next_renewal_date", ">=", min_next_renewal_date),
                        ("next_renewal_date", "<=", today),
                    ],
                ]
            )
        return super().get_subscriptions_for_renewal(
            additional_domain,
            max_next_renewal_date=max_next_renewal_date,
            min_next_renewal_date=min_next_renewal_date,
            **kwargs,
        )

    def get_subscriptions_need_renewal_date(
        self, additional_domain=None, offset=0, limit=None, order=None, count=False
    ):
        """Get the subscriptions that need renewal dates.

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
            ("next_subscription_id", "=", False),
            ("next_renewal_date", "=", False),
            # NOTE: there are come active subscriptions with no end date.
            ("subscription_end_date", "!=", False),
        ]
        domain = AND([additional_domain or [], base_domain])
        return self.search(domain, offset=offset, limit=limit, order=order, count=count)

    def compute_renewal_date(self, handle_stragglers=True):
        """Compute next renewal date."""
        # Singleton expected. Do not check it to avoid performance impact.
        renewal_date = self.account_id._get_next_renewal_date(self, handle_stragglers=handle_stragglers)
        if renewal_date:
            self.next_renewal_date = renewal_date

    def write(self, vals):
        if any(f in vals for f in ("sub_renewal_default", "subscription_end_date")):
            vals["next_renewal_date"] = False
            self._reset_next_renewal_date(set_to_false=False)
        return super().write(vals)

    def _reset_next_renewal_date(self, set_to_false=True, trigger_recompute=True):
        if set_to_false:
            self.next_renewal_date = False
        if trigger_recompute:
            self.env.ref(
                "cgs_renewal.cgs_renewal_compute_renewal_date_schedule_action"
            )._trigger()

    def _domain_for_duplicated(self, quote, product):
        res = super()._domain_for_duplicated(quote, product)
        return AND(
            [
                res,
                [
                    ("subscription_start_date", "=", quote.subscription_start_date),
                    ("subscription_end_date", "=", quote.subscription_end_date),
                ],
            ]
        )


class ResPartner(models.Model):
    _inherit = "res.partner"

    def _prepare_renewal_quote(self, subscription, default=None):
        # TODO: Implement timing values. This implementation is just for testing.
        #  like subscription_start_date, subscription_end_date, validity_date, ...
        res = super()._prepare_renewal_quote(subscription, default)
        end_date = subscription.subscription_end_date
        res.update(
            {
                "subscription_start_date": fields.Date.add(end_date, days=1),
                "subscription_end_date": fields.Date.add(end_date, years=1),
                "validity_date": end_date,
            },
        )
        return res

    def _prepare_renewal(self, subscription, quote, default=None):
        res = super()._prepare_renewal(subscription, quote, default)
        # Use the same values recently computed for the quote.
        res.update(
            {
                "subscription_start_date": quote.subscription_start_date,
                "subscription_end_date": quote.subscription_end_date,
            }
        )
        return res

    def _get_next_renewal_date(self, subscription, handle_stragglers=True):
        """Get the date in which the subscription should be renewed.

        :param subscription: sale.order.line singleton recordset. Subscription to renew.
        :param bool handle_stragglers: if True, next renewal date will be postponed if the quote was
                                       created after the expected date (default: True)

        :rtype: date
        :returns: next renewal date.
        """
        if (
            not subscription.product_template_id.subscription_type
            or subscription.product_template_id.subscription_type == "none"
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
        is_ar = subscription._is_ar()
        auto_invoiced = self.implied_renewal_billing_method_id == self.env.ref(
            "cgs.billing_method_auto_invoice"
        )
        if is_ar:
            renewal_timing_property = self.implied_ar_filing_timing
        else:
            renewal_timing_property = self.implied_sub_renewal_timing
        delta_args = {}
        if renewal_timing_property.value == "monthly":
            if is_ar:
                # Monthly (120 day notice)
                # AND AR
                delta_args["months"] = 4
            elif auto_invoiced:
                # Monthly (30 day notice)
                # AND Not AR
                # AND Auto-Invoiced (30 days before renewal period)
                delta_args["months"] = 2
            else:
                # Monthly (30 day notice)
                # AND Not AR
                # AND (Pre-pay (Credit Card) with Auto-Charge
                #      OR Pre-pay (Invoicing)
                #      OR Manually Invoiced
                delta_args["months"] = 1
        elif renewal_timing_property.value == "quarterly":
            delta_args["month"] = fields.Date.start_of(
                subscription.subscription_end_date, "quarter"
            ).month
            if is_ar:
                # Quarterly (120 day notice)
                # AND AR
                delta_args["months"] = 4
            elif auto_invoiced:
                # Quarterly (30 day notice)
                # AND Not AR
                # AND Auto-Invoiced (30 days before renewal period)
                delta_args["months"] = 2
            else:
                # Quarterly (30 day notice)
                # AND Not AR
                # AND (Pre-pay (Credit Card) with Auto-Charge
                #      OR Pre-pay (Invoicing)
                #      OR Manually Invoiced
                delta_args["months"] = 1
        else:  # if renewal_timing_property.value == "yearly":
            month = int(self.implied_yearly_renewal_month)
            delta_args["month"] = month
            if subscription.subscription_end_date.month < month:
                # If the month is other than Jan, then we need
                # to ensure to use the period's starts year.
                delta_args["year"] = subscription.subscription_end_date.year - 1
            if is_ar:
                # Yearly (90 day notice)
                # AND AR
                delta_args["months"] = 3
            elif auto_invoiced:
                # Yearly (30 day notice)
                # AND Not AR
                # AND Auto-Invoiced (30 days before renewal period)
                delta_args["months"] = 3
            else:
                # Yearly (30 day notice)
                # AND Not AR
                # AND (Pre-pay (Credit Card) with Auto-Charge
                #      OR Pre-pay (Invoicing)
                #      OR Manually Invoiced
                delta_args["months"] = 1
        res = fields.Date.subtract(
            subscription.subscription_end_date, **delta_args
        ).replace(
            day=1
        )  # renewals will be created 1st of each month by default.
        # Add n years delay to NRD for straggler subscriptions.
        create_date = fields.Date.add(subscription.create_date.date(), day=1)
        while handle_stragglers and create_date >= res:
            res = fields.Date.add(res, years=1)
        return res

    def _get_due_date(self, expiration_date, is_ar=True, is_filing=False):
        """Get due date from the renewal settings.

        :param date expiration_date: Reference date for the calculation.
        :param bool is_ar: If it is for AR or not.
        :param bool is_filing: If it is for AR or not.

        :rtype: date
        :returns: Due date.
        """
        auto_invoiced = self.implied_renewal_billing_method_id == self.env.ref(
            "cgs.billing_method_auto_invoice"
        )
        if is_ar:
            renewal_timing_property = self.implied_ar_filing_timing
        else:
            renewal_timing_property = self.implied_sub_renewal_timing
        delta_args = {}
        if renewal_timing_property.value == "monthly":
            if auto_invoiced:
                # Monthly (30 day notice)
                # AND Auto-Invoiced (30 days before renewal period)
                delta_args["months"] = 1
        elif renewal_timing_property.value == "quarterly":
            delta_args["month"] = fields.Date.start_of(expiration_date, "quarter").month
            if auto_invoiced:
                # Quarterly (30 day notice)
                # AND Auto-Invoiced (30 days before renewal period)
                delta_args["months"] = 1
        else:  # if renewal_timing_property.value == "yearly":
            month = int(self.implied_yearly_renewal_month)
            delta_args["month"] = month
            if expiration_date.month < month:
                # If the month is other than Jan, then we need
                # to ensure to use the period's starts year.
                delta_args["year"] = expiration_date.year - 1
            if auto_invoiced:
                # Yearly (30 day notice)
                # AND Auto-Invoiced (30 days before renewal period)
                delta_args["months"] = 1
        # The due date will be 1st of each month by default.
        res = fields.Date.subtract(expiration_date, **delta_args).replace(day=1)

        # Add extra response deadline days for AR filings.
        if is_filing and not auto_invoiced:
            res = self._subtract_response_deadline(res)

        return max(fields.Date.today(), res)

    def _subtract_response_deadline(self, due_date):
        """Subtract response deadline days from the due date."""
        business_days = VALID_RESPONSE_DEADLINE_VALUES_MAP.get(
            self.implied_ar_response_deadline_id.value
        )
        if business_days:
            us_holidays = holidays.UnitedStates()
            while business_days:
                if (
                    due_date.weekday() < WEEKDAY_SATURDAY
                    and due_date not in us_holidays
                ):
                    business_days -= 1
                due_date = fields.Date.subtract(due_date, days=1)
        return due_date

    def write(self, vals):
        res = super().write(vals)
        # Note: check if the renewal timing setting is changed, then reset the
        #  active subscriptions next renewal date.
        props = []
        ar_filter = None
        if vals.get("sub_renewal_timing_id"):
            props.append(("sub_renewal_timing_id", None))
            ar_filter = False
        if vals.get("ar_filing_timing_id"):
            props.append(("ar_filing_timing_id", None))
            ar_filter = True if ar_filter is None else None
        if vals.get("yearly_renewal_month"):
            props.append(
                ("yearly_renewal_month", SUBSCRIPTION_INHERIT_PARENT_SETTING[0])
            )
            ar_filter = None
        if vals.get("renewal_billing_method_id"):
            props.append(("renewal_billing_method_id", None))
            ar_filter = None
        if vals.get("sub_renewal_default"):
            props.append(
                ("sub_renewal_default", SUBSCRIPTION_INHERIT_PARENT_SETTING[0])
            )
        if props:
            self._reset_subscriptions_next_renewal_date(props, ar_filter=ar_filter)
        return res

    def _get_inherited_accounts(
        self, properties, inherit_value=SUBSCRIPTION_INHERIT_PARENT_SETTING[1]
    ):
        """Get all the accounts inheriting setting in `property_field_name` including `self`.

        :param property_field_name: property field name.

        :rtype: res.partner recordset.
        :returns: Accounts.
        """
        base_domain = [(k, "=", v or inherit_value) for k, v in properties]
        res = self
        records = self
        while records:
            res += records
            records = records.search(
                AND(
                    [
                        base_domain,
                        [
                            ("parent_id", "in", records.ids),
                            ("cgs_type", "=", "account"),
                        ],
                    ]
                )
            )
        return res

    def _reset_subscriptions_next_renewal_date(
        self,
        properties,
        ar_filter=None,
        inherit_value=SUBSCRIPTION_INHERIT_PARENT_SETTING[1],
    ):
        """Reset the next subscription date on subscriptions from `self` accounts and
        sub accounts inheriting the setting.

        :param property_field_name: property field name.
        :param ar_filter: None for no filter at all, True or False to use as value to filter.
        :param inherit_value: Value for inherited option.
        """
        impacted_accounts = self._get_inherited_accounts(
            properties, inherit_value=inherit_value
        )
        domain = [
            ("account_id", "in", impacted_accounts.ids),
            ("is_active_subscription", "=", True),
            ("next_subscription_id", "=", False),
            ("next_renewal_date", "!=", False),
        ]
        if ar_filter is not None:
            ar_domain = self.self.env["sale.order.line"]._get_ar_domain(not ar_filter)
            domain = AND([domain, ar_domain])
        self.env["sale.order.line"].search(domain)._reset_next_renewal_date()


class ResCompany(models.Model):
    _inherit = "res.company"

    def write(self, vals):
        res = super().write(vals)
        # Note: check if the renewal timing setting is changed, then reset the
        #  active subscriptions next renewal date.
        props = []
        ar_filter = None
        if vals.get("sub_renewal_timing_id"):
            props.append(("sub_renewal_timing_id", None))
            ar_filter = False
        if vals.get("ar_filing_timing_id"):
            props.append(("ar_filing_timing_id", None))
            ar_filter = True if ar_filter is None else None
        if vals.get("yearly_renewal_month"):
            props.append(
                ("yearly_renewal_month", SUBSCRIPTION_INHERIT_PARENT_SETTING[0])
            )
            ar_filter = None
        if vals.get("renewal_billing_method_id"):
            props.append(("renewal_billing_method_id", None))
            ar_filter = None
        if vals.get("sub_renewal_default"):
            props.append(
                ("sub_renewal_default", SUBSCRIPTION_INHERIT_PARENT_SETTING[0])
            )
        if props:
            main_accounts = self.sudo()._get_inherited_accounts(props)
            main_accounts._reset_subscriptions_next_renewal_date(
                props, ar_filter=ar_filter
            )
        return res

    def _get_inherited_accounts(
        self, properties, inherit_value=SUBSCRIPTION_INHERIT_PARENT_SETTING[1]
    ):
        """Get the main accounts inheriting setting in `property_field_name`.

        :param property_field_name: property field name.

        :rtype: res.partner recordset.
        :returns: Accounts.
        """
        base_domain = [(k, "=", v or inherit_value) for k, v in properties]
        return self.env["res.partner"].search(
            AND(
                [
                    base_domain,
                    [
                        ("company_id", "in", self.ids),
                        ("parent_id", "=", False),
                        ("cgs_type", "=", "account"),
                    ],
                ]
            )
        )


class CgsEntityUnit(models.Model):
    _inherit = "cgs.entity.unit"

    def write(self, vals):
        res = super().write(vals)
        if vals.get("status"):
            self._reset_subscriptions_next_renewal_date()
        return res

    def _reset_subscriptions_next_renewal_date(self):
        domain = [
            ("fulfillment_workflow_id.entity_unit_id", "in", self.ids),
            ("is_active_subscription", "=", True),
            ("next_subscription_id", "=", False),
            ("next_renewal_date", "!=", False),
        ]
        self.env["sale.order.line"].search(domain)._reset_next_renewal_date()
