from odoo import fields, models, api
from odoo.osv.expression import AND
from odoo.tools.image import image_data_uri

# Constants
EMAIL_TEMPLATE_RENEWAL = "cgs_renewal.email_template_renewal_single_quote_sale"
EMAIL_TEMPLATE_PROFORMA = (
    "cgs_renewal.email_template_proforma_renewal_single_quote_sale"
)
EMAIL_LAYOUT = "cgs.mail_notification_renewal_single_quote_and_proforma"
SPECIAL_ACCOUNT_NUMBER = "CPA-24-29888"

BRACKET_RULES = {
    1: [
        {"months": -1, "days": 7},
        {"months": -1, "days": 15},
        {"months": -1, "days": 25},
        {"days": -2},
    ],
    2: [
        {"months": -2, "days": 7},
        {"months": -2, "days": 15},
        {"months": -2, "days": 25},
        {"months": -1, "days": -2},
    ],
    3: [
        {"months": -3, "days": 15},
        {"months": -2},
        {"months": -2, "days": 15},
        {"months": -1},
        lambda extra_days: {"days": -15 - extra_days},
        lambda extra_days: {"days": -7 - extra_days},
        lambda extra_days: {"days": -2 - extra_days},
    ],
    4: [
        {"months": -4, "days": 15},
        {"months": -3},
        {"months": -3, "days": 15},
        {"months": -2},
        lambda extra_days: {"days": -15 - extra_days},
        lambda extra_days: {"days": -7 - extra_days},
        lambda extra_days: {"days": -2 - extra_days},
    ],
}


class DripCampaignMixin(models.AbstractModel):
    """
    Mixin class for handling drip campaign-related functionalities.

    This class extends the `mail.thread` behavior and provides a structure for managing
    email campaigns through method handling. It acts as a base for other models that
    require drip campaign functionality, and it defines functionalities such as preparing
    email context and sending emails. Must be inherited to be useful.

    Attributes:
        _name: Str, technical name of the model.
        _inherit: Str, inherited behavior from the `mail.thread` model.
        _account_field: Any, a placeholder to be defined in descendant models.
        next_email_date: Date, represents the date for the next email to be sent.
    """

    _name = "drip.campaign.mixin"
    # Descendant models must inherit from "mail.thread"
    # _inherit = "mail.thread"
    _account_field = None  # Must be defined in descendant models.
    _due_date_field = "due_date"  # Must be defined in descendant models.
    _drip_campaign_template = None  # Must be defined in descendant models.

    next_drip_mail_date = fields.Date(copy=False)

    @property
    def _account(self):
        """
        Gets the account associated with the current instance.

        This property retrieves the account based on the `_account_field` value. If
        the `_account_field` exists in the `_fields`, the corresponding account will
        be returned. Otherwise, it returns a default value associated with the
        `res.partner` model.

        Returns:
            res.partner: The account associated with the `_account_field` or the
            default `res.partner` model instance.
        """
        account = (
            self[self._account_field]
            if self._account_field in self._fields
            else self.env["res.partner"]
        )
        return account

    @property
    def _root_account(self):
        """
        Returns the root account identifier associated with the current account.

        Attributes:
            _root_account (Any): Represents the unique identifier of the root account 
            derived from the current account's root parent ID. The value is accessed 
            from the `_account` attribute.
        """
        return self._account.root_parent_id

    def get_account_logo(self):
        """
        Gets the account logo for the associated root account.

        Returns:
            str or None: A data URI representing the account logo image if available,
            otherwise None.
        """
        account = self._account

        while account and not account.secondary_logo:
            account = account.parent_id

        image = account.secondary_logo
        return image_data_uri(image) if image else None

    def action_send_mail(self, manual=False, after_of=None):
        """
        Sends an email based on the specified context and updates the next scheduled email date.

        This method prepares the context for an email by leveraging the `_prepare_email_context`
        method. Depending on the context, it sends an email either using a specified template
        or without a template. After sending the email, it computes and sets the date for the
        next scheduled email.

        Args:
            manual (bool): Indicates if the operation is triggered manually or automatically. Defaults to False.
            after_of (Optional[datetime.datetime]): A reference datetime after which the next drip email date should
                be calculated. Defaults to None.

        Returns:
            dict: The context used for email composition. Returns None if no email is sent.
        """
        should_be_sent = self._is_eligible_for_email(manual)
        ctx = should_be_sent and self._prepare_email_context()
        if should_be_sent and ctx:
            kwargs = {"composition_mode": ctx.get("default_composition_mode")}
            template_id = ctx.get("default_template_id")
            if template_id:
                self.with_context(**ctx).message_post_with_template(
                    template_id, **kwargs
                )
            else:
                self.with_context(**ctx).message_post(**kwargs)
        if not manual and (should_be_sent or self.next_drip_mail_date):
            next_drip_mail_date = (
                self._get_next_drip_mail_date(after_of) if should_be_sent else False
            )
            if next_drip_mail_date != self.next_drip_mail_date:
                self.next_drip_mail_date = next_drip_mail_date
        return ctx

    def _is_eligible_for_email(self, forced=True):
        """
        Determines if the account is eligible to send a renewal email based on the
        account's settings or if the email is being forced to send.

        Args:
            forced (bool): Indicates whether the email should be forced to send
                regardless of account settings. Defaults to True.

        Returns:
            bool: True if the email should be sent, either because it is forced or
                account settings allow it. False otherwise.
        """
        return forced or self._account.renewal_email_enabled

    def _sanitize_hex(self, value, default=None):
        # Fetch only Hex Code as the colour value should only include hex code to be used in template
        if value and value.startswith('#') and len(value) >= 7:
            return value[:7]
        return default  # fallback

    def _prepare_email_context(self):
        """
        Prepares the email context for sending emails.

        Summary:
        The `_prepare_email_context` method constructs a dictionary containing default
        values and additional context required for sending emails. This method extracts
        necessary information from the current object and the environment to populate
        the context.

        Returns:
            dict: A dictionary with default email context values including the current
            model name, record ID, email template details, and flags for email
            composition and customization.

        Raises:
            None
        """
        root_account = self._root_account
        account = self._account  # current account
        template_id = self._get_email_template_id()

        # Use implied branding fields
        web_help_url = account.implied_web_help_url_id.value or ''
        from_email = account.implied_default_from_email_id.value or ''
        from_name = account.implied_default_from_name_id.name if account.implied_default_from_name_id else ''
        signature_line = account.implied_brand_signature_line_id.value or ''

        # Fetch the "co-branded" value from XML record
        co_branded_ref = self.env.ref("cgs.branding_co_branded", raise_if_not_found=False)
        show_secondary_logo = co_branded_ref and account.implied_co_branded_id == co_branded_ref and bool(self.get_account_logo())

        primary_logo = None
        if account.company_id and account.company_id.header_logo:
            primary_logo = image_data_uri(account.company_id.header_logo)

        if from_name and not from_name.startswith('"'):
            from_name = f'"{from_name}"'

        # Fetch only Hex Code
        header_color = self._sanitize_hex(account.header_color, '#8E086B')
        cta_button_color = self._sanitize_hex(account.cta_button_color, '#875A7B')

        email_from = f"{from_name or from_email} <{from_email}>" if from_email else ""

        return {
            "default_model": self._name,
            "default_res_id": self.id,
            "default_use_template": bool(template_id),
            "default_template_id": template_id,
            "custom_layout": EMAIL_LAYOUT,
            "default_composition_mode": "comment",
            "mark_so_as_sent": True,
            "proforma": self.env.context.get("proforma", False),
            "force_email": True,
            # TODO: Update this logic once story - GALAXY-1855
            "secondary_logo_url": show_secondary_logo,
            "account_name": account.name,
            # Branding values
            "from_email": from_email,
            "from_name": from_name,
            "signature_line": signature_line,
            "web_help_url": web_help_url,
            "header_color": header_color,
            "cta_button_color": cta_button_color,
            "primary_logo": primary_logo,
            "email_from": email_from
        }

    def _get_email_template_id(self):
        """
        Retrieve the email template ID based on the provided XML ID.

        This method checks whether a drip campaign template is set and attempts
        to resolve its ID using the `_xmlid_to_res_id` method from the `ir.model.data`
        model. If the template is not specified, it returns `False`.

        Returns:
            int | bool: The resolved email template ID if found, or `False` if no
            template is specified or the template ID cannot be found.
        """
        return (
            self.env["ir.model.data"]._xmlid_to_res_id(
                self._drip_campaign_template, raise_if_not_found=False
            )
            if self._drip_campaign_template
            else False
        )

    def _get_next_drip_mail_date(self, after_of=None):
        """
        Determines the next drip mail date for the current instance.

        This method calculates the date for the next drip email
        based on the creation date and the value of the due date field
        for the instance.

        Returns:
            datetime: The calculated next drip mail date.
        """
        return self._next_drip_mail_date(
            fields.Date.context_today(self, self.create_date),
            self[self._due_date_field],
            after_of,
        )

    @staticmethod
    def _get_drip_date_bracket(create_date, due_date):
        """
        Determines the number of months between the provided `create_date` and
        `due_date` to calculate the drip date bracket.

        Parameters:
            create_date (date): The starting date for the calculation.
            due_date (date): The ending date to compare `create_date` against.

        Returns:
            int: The drip date bracket, a number between 0 and 4 inclusive.
        """
        bracket = 0
        max_brackets = max(BRACKET_RULES)
        while (
            bracket <= max_brackets
            and fields.Date.add(create_date, months=bracket, day=1) < due_date
        ):
            bracket += 1
        return bracket

    def _next_drip_mail_date(self, create_date, due_date, after_of=None):
        """
        Determine the next applicable date to send a drip mail based on specified rules,
        taking into account the creation date, due date, and current date.

        Args:
            create_date: The date when the mail or related entity was created.
            due_date: The expected due date for a specific occurrence or action.

        Returns:
            The next date considered valid for sending a drip mail according to applied
            rules, or False if no further date applies or inputs are invalid.
        """
        if not (create_date and due_date):
            return False
        today = after_of or fields.Date.context_today(self)
        extra_time = 0
        # The due date is other than the 1st day of the month only
        # if extra time was added via response deadline (AR Filing).
        if due_date.day > 1:
            temp = fields.Date.add(due_date, day=1, months=1)
            extra_time = (temp - due_date).days
            due_date = temp
        bracket = self._get_drip_date_bracket(create_date, due_date)
        for rule in BRACKET_RULES.get(bracket, []):
            # Special case that needs extra time to be included (AR Filing).
            if callable(rule):
                rule = rule(extra_time)
            next_date = fields.Date.add(due_date, **rule)
            # Return first future date.
            if next_date > today:
                return next_date
        return False


class MailThread(models.AbstractModel):
    _inherit = "mail.thread"

    def message_post_with_template(self, *args, email_layout_xmlid=None, **kwargs):
        # Force the renewal email layout for all related communications.
        renewal_checking_method = getattr(self, "_is_eligible_for_email", lambda forced: False)
        if not self.env.context.get("force_layout") and renewal_checking_method(forced=True):
            email_layout_xmlid = EMAIL_LAYOUT
        return super().message_post_with_template(*args, email_layout_xmlid=email_layout_xmlid, **kwargs)


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    def create_ar_filing(self, send=True, **kwargs):
        res = super().create_ar_filing(send=send, **kwargs)
        if send:
            res.action_send_mail()
        return res

    def create_renewal(self, send=True, **kwargs):
        res = super().create_renewal(send=send, **kwargs)
        if send:
            res.action_send_mail()
        return res


class SaleOrder(models.Model):
    _name = "sale.order"
    _inherit = [_name, "drip.campaign.mixin"]
    _account_field = "ordered_for_id"
    _drip_campaign_template = EMAIL_TEMPLATE_RENEWAL

    @api.model
    def action_share(self):
        res = super(SaleOrder, self).action_share()
        res['context']['hide_share_link'] = self._is_eligible_for_email(forced=True)
        return res

    def _prepare_email_context(self):
        res = super()._prepare_email_context()

        if not res or not res.get("default_template_id"):
            return False

        res.update(model_description=self.type_name)
        return res

    def _is_eligible_for_email(self, forced=True, *args, **kwargs):
        if not super()._is_eligible_for_email(*args, forced=forced, **kwargs):
            return False
        if not forced and self.ro_ordered_for_id._is_renewal_proforma_required():
            return False
        config = self.env["ir.config_parameter"].sudo()
        company_ids = [
            int(i)
            for i in config.get_param(
                "cgs.single_quote_renewal_email_company_ids"
            ).split(",")
        ]
        return self.company_id.id in company_ids and (
            self.auto_convert or self.auto_created
        )

    def get_record_to_send_email(
        self, date_to_process=None, additional_domain=None, limit=None, order=None
    ):
        if not date_to_process:
            date_to_process = fields.Date.context_today(self)
        domain = [
            ("state", "in", ("draft", "sent")),
            ("next_drip_mail_date", "=", date_to_process),
        ]
        domain = AND([additional_domain or [], domain])
        return self.search(domain, limit=limit, order=order)

    def action_quotation_send(self):
        res = super().action_quotation_send()
        if res["res_model"] == "mail.compose.message" and self._is_eligible_for_email(
            forced=True
        ):
            res["context"].update(**self._prepare_email_context())
        return res


class CgsProformaInvoice(models.Model):
    _name = "cgs.proforma.invoice"
    _inherit = [_name, "drip.campaign.mixin"]
    _account_field = "account_id"
    _drip_campaign_template = EMAIL_TEMPLATE_PROFORMA

    @api.model
    def action_share(self):
        res = super(CgsProformaInvoice, self).action_share()
        res['context']['hide_share_link'] = self._is_eligible_for_email(forced=True)
        return res

    def action_proforma_send(self):
        ctx = self._prepare_email_context()
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'mail.compose.message',
            'views': [(False, 'form')],
            'view_id': False,
            'target': 'new',
            'context': ctx,
        }

    def create_renewal_proforma(self, quotes, partner_id, default=None, send=True):
        res = super().create_renewal_proforma(
            quotes, partner_id, default=default, send=send
        )
        if send:
            res.action_send_mail()

    def _is_eligible_for_email(self, *args, **kwargs):
        return super()._is_eligible_for_email(*args, **kwargs) and self.auto_renewal

    def get_record_to_send_email(
        self, date_to_process=None, additional_domain=None, limit=None, order=None
    ):
        if not date_to_process:
            date_to_process = fields.Date.context_today(self)
        domain = [
            ("state", "in", ("posted", "sent")),
            ("next_drip_mail_date", "=", date_to_process),
        ]
        domain = AND([additional_domain or [], domain])
        return self.search(domain, limit=limit, order=order)
