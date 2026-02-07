from odoo import models, fields, Command, exceptions
from odoo.osv.expression import AND, FALSE_DOMAIN


def _log_error(self, title, error_message, message_post, **update_values):
    """Log error at the renewal workflow."""
    # Handle raw Exception instances.
    error_message = str(error_message)
    with self.pool.cursor() as cr:
        self.flush()
        new_env_self = self.with_env(self.env(cr=cr))
        if update_values:
            new_env_self.write(update_values)
        if callable(message_post):
            message = f"""
            <p>
                <b>{title}</b>
            </p>
            """ + "".join(f"<p>{line}</p>" for line in error_message.split("\n"))
            for record in new_env_self:
                message_post(record)(body=message)


class DuplicatedSubscription(exceptions.UserError):

    def __init__(self, message, duplicated_id):
        self.duplicated_id = duplicated_id
        super().__init__(message)


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    # TODO: Unsure if we need keep tracking on prev/next renewal, but would be helpful.
    #  Do we need a migration?
    next_subscription_id = fields.Many2one("sale.order.line", copy=False)
    prev_subscription_ids = fields.One2many("sale.order.line", "next_subscription_id")
    renewal_error = fields.Boolean(copy=False)
    last_renewal_error_date = fields.Datetime(copy=False)
    # Needed to enable filter in sale orders
    active_renewal_error = fields.Boolean(
        compute="compute_active_renewal_error",
        search="search_active_renewal_error",
        copy=False,
    )

    def compute_active_renewal_error(self):
        for line in self:
            line.active_renewal_error = (
                line.renewal_error
                and line.is_active_subscription
                and not line.next_subscription_id
            )

    def search_active_renewal_error(self, operator, value):
        if operator not in ("=", "!="):
            return FALSE_DOMAIN
        if operator == "=" and value or operator == "!=" and not value:
            return [
                ("renewal_error", "=", True),
                ("is_active_subscription", "=", True),
                ("next_subscription_id", "=", False),
            ]
        else:
            return [
                "|",
                "|",
                "|",
                ("renewal_error", "=", False),
                ("is_active_subscription", "=", False),
                ("next_subscription_id", "!=", False),
            ]

    def get_subscriptions_for_renewal(
        self,
        additional_domain=None,
        offset=0,
        limit=None,
        order=None,
        count=False,
        skip_errors=False,
        **kwargs,
    ):
        """Get the subscriptions that require renewal.

        Interface for the renewals process.

        :param additional_domain: :ref:`A search domain <reference/orm/domains>`
                                   to add to search for subscriptions for renewal.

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
        base_domain = [
            ("is_active_subscription", "=", True),
            ("next_subscription_id", "=", False),
        ]
        if skip_errors:
            base_domain.append(("renewal_error", "=", False))
        domain = AND([additional_domain or [], base_domain])
        return self.search(domain, offset=offset, limit=limit, order=order, count=count)

    def create_renewal(self, order_default=None, line_default=None, **kwargs):
        """Create a new renewal quote.

        :param dict order_default: default values for renewal quote values.
        :param dict line_default: default values for renewal line values.
        :param any kwargs: dynamic parameters for extensions.

        :rtype: sale.order singleton recordset
        :returns: new renewal quote.
        """
        # Singleton expected. Do not check it to avoid performance impact.
        self = self.with_company(self.company_id)
        res = self._create_renewal_quote(order_default)
        self._create_renewal(res, line_default)
        return res

    def _create_renewal_quote(self, default=None):
        """Create new renewal quote.

        :param dict default: default values for renewal quote values.

        :rtype: sale.order singleton recordset
        :returns: new renewal quote."""
        # Singleton expected. Do not check it to avoid performance impact.
        new_renewal_values = self.account_id._prepare_renewal_quote(
            self, default=default
        )
        return self.env["sale.order"].create(new_renewal_values)

    def _create_renewal(self, quote, default=None):
        """Create new quote line.

        :param dict default: default values for renewal line values.

        :rtype: sale.order.line singleton recordset
        :returns: new renewal line.
        """
        # Singleton expected. Do not check it to avoid performance impact.
        renewal_product = self.account_id._get_renewal_product(self)
        return self._create_line(
            quote,
            product=renewal_product,
            default=self.account_id._prepare_renewal(self, quote, default),
        )

    def _create_line(self, quote, product, default=None, check_for_duplicated=True):
        """Create new quote line.

        :param sale.order singleton recordset quote: new-created quote.
        :param product.template singleton recordset product: product template.
        :param dict default: default values for renewal line values.
        :param bool check_for_duplicated: If True, check for an existing auto created
                                          quote for the same product and entity.
                                          (default: True)

        :rtype: sale.order.line singleton recordset
        :returns: new renewal line.
        """
        # Singleton expected. Do not check it to avoid performance impact.
        kwargs = dict(product_name=product.name, jurisdiction=self.jurisdiction_id)
        if self.entity_id:
            kwargs["entity"] = self.entity_id
        if self.jurisdiction_id:
            kwargs["jurisdiction"] = self.jurisdiction_id
        if self.filing_speed_id:
            kwargs["filing_speed"] = self.filing_speed_id
        if self.sub_jurisdiction_id:
            kwargs["sub_jurisdiction"] = self.sub_jurisdiction_id
        if self.jurisdiction_type_id:
            kwargs["jurisdiction_type"] = self.jurisdiction_type_id
        variant = quote._get_product(**kwargs)
        if check_for_duplicated and len(variant) == 1:
            self.check_for_duplicated(quote, variant)
        res = quote._create_order_line(
            product=variant,
            default=default,
            **kwargs,
        )
        return res

    def check_for_duplicated(self, quote, product):
        """Check there is no other quote for same product and entity.

        :param sale.order singleton recordset quote: new-created quote.
        :param product.template singleton recordset product: product template.

        :returns: raise DuplicatedRenewal exception otherwise.
        """
        # Singleton expected. Do not check it to avoid performance impact.
        # check for duplicated
        domain = self._domain_for_duplicated(quote, product)
        duplicated = self.search(
            domain,
            limit=1,
        )
        if duplicated:
            original = (
                duplicated.prev_subscription_ids.filtered_domain(
                    [("renewal_error", "=", False)]
                )
                or duplicated
            ).order_id[:1]
            raise DuplicatedSubscription(
                f"Duplicated Subscription. Order: {original.display_name}",
                duplicated_id=duplicated.id,
            )

    def _domain_for_duplicated(self, quote, product):
        """Build the domain to look for previously created duplicated subscription

        :param sale.order singleton recordset quote: new-created quote.
        :param product.template singleton recordset product: product template.

        :rtype: Odoo domain
        """
        return [
            ("state", "in", ("draft", "sent")),
            ("product_id", "=", product.id),
            ("entity_id", "=", self.entity_id.id),
            ("order_id.auto_convert", "=", True),
            ("order_id.auto_created", "=", True),
        ]

    def _is_ar(self):
        """Get if it is an AR Subscription

        :rtype: bool
        """
        return self.filtered_domain(self._get_ar_domain())

    def _get_ar_domain(self, reverse=False, exclude_filing=False):
        """Get domain for AR Subscriptions.

        :param bool reverse: If True get the reversed domain (default: False)
        :param bool exclude_filing: If True don't include subs with filing (default: False)

        :rtype: Odoo domain
        """
        return [
            (
                "product_template_id",
                "not in" if reverse else "in",
                self._get_ar_products(exclude_filing=exclude_filing).ids,
            )
        ]

    def _get_ar_products(self, exclude_filing=False):
        """Get the AR Subscriptions products
        :param bool exclude_filing: If True don't include subs with filing (default: False)

        :rtype: product.template recordset
        :returns: AR Subscription products.
        """
        res = self.env.ref(
            "cgs.product_template_managed_annual_report_service_fee_only"
        )
        res += self.env.ref(
            "cgs.product_template_managed_annual_report_renewal_fee_only"
        )
        if not exclude_filing:
            res += self.env.ref(
                "cgs.product_template_managed_annual_report_service_state_fee"
            )
            res += self.env.ref(
                "cgs.product_template_managed_annual_report_renewal_service_state_fee"
            )
        return res


class ResPartner(models.Model):
    _inherit = "res.partner"

    def _prepare_renewal_quote(self, subscription, default=None):
        """Get the values for the new renewal quote.

        :param subscription: sale.order.line singleton recordset. Subscription to renew.
        :param dict default: default values for renewal quote values.

        :rtype: dict
        :returns: values for the new renewal quote.
        """
        # TODO: Get renewal settings from the account.
        #  If we get all the values from the expiring subscription we could loss
        #  updates at the account level like changes in the primary and billing contacts.
        prev_order = subscription.order_id
        if prev_order.ordered_for_id != self:
            raise exceptions.UserError(
                "The Entity belongs to a different account than the Order Account."
            )
        partner_invoice_id = self._get_renewal_invoice_contact()
        res = default or {}
        if prev_order.partner_webhook_url:
            res["partner_webhook_url"] = prev_order.partner_webhook_url
        res.update(
            {
                "partner_id": prev_order.partner_id.id,
                "ordered_for_id": prev_order.ordered_for_id.id,
                "partner_invoice_ids": [Command.set([partner_invoice_id])],
                "partner_shipping_ids": [
                    Command.set(prev_order.partner_shipping_ids.ids)
                ],
                "partner_shipping_cc_ids": [
                    Command.set(prev_order.partner_shipping_cc_ids.ids)
                ],
                "partner_invoice_id": partner_invoice_id,
                "partner_shipping_id": prev_order.partner_shipping_id.id,
                "pricelist_id": prev_order.pricelist_id.id,
                "entity_id": subscription.entity_id.id,
                "user_id": prev_order.user_id.id,
                "auto_created": True,
                "auto_convert": True,
                "subscription_start_type": "specific_date",
                "subscription_end_type": "specific_date",
            }
        )
        return res

    def _get_renewal_invoice_contact(self, raise_if_not_found=True):
        """
        Retrieves the renewal invoice contact for the billing responsible party.

        The method determines the renewal invoice contact by inspecting billing and
        primary contacts associated with the billing responsible party account. If
        no valid contact is found, the method can optionally raise an error.

        Args:
            raise_if_not_found (bool, optional): Indicates whether to raise a
                UserError if no contact is found. Defaults to True.

        Returns:
            int | bool: The ID of the renewal invoice contact if found, or False.

        Raises:
            UserError: If no billing or primary contact is found and
                `raise_if_not_found` is True.
        """
        partner_invoice_id = None
        if self.implied_billing_responsible_party_id != self.env.ref(
            "cgs.billing_responsible_party_top_level"
        ):
            billing_responsible_party_id = self
        else:
            billing_responsible_party_id = self.get_root_parent()
        billing_contact = billing_responsible_party_id._get_billing_contacts()[:1]
        if billing_contact:
            partner_invoice_id = billing_contact
        if not partner_invoice_id:
            primary_contact = billing_responsible_party_id._get_primary_contacts()[:1]
            if primary_contact:
                partner_invoice_id = primary_contact
        if not partner_invoice_id and raise_if_not_found:
            raise exceptions.UserError(
                f"The Billing Responsible Party account '{billing_responsible_party_id.name}' has no Billing or Primary contact."
            )
        return partner_invoice_id.id if partner_invoice_id else False

    def _prepare_renewal(self, subscription, quote, default=None):
        """Get the extra values for the new renewal line.

        :param subscription: sale.order.line singleton recordset. Subscription to renew.
        :param dict default: default values for renewal line values.

        :rtype: dict
        :returns: values for the new renewal line.
        """
        res = default or {}
        res.update({"prev_subscription_ids": [Command.set(subscription.ids)]})
        return res
