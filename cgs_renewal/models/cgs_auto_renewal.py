import logging
from datetime import datetime, date, time

from dateutil.relativedelta import relativedelta

from odoo import fields, models, api, registry
from odoo.addons.cgs.const import PRODUCT_NAME_AR, PRODUCT_NAME_AR_OPT_IN, PRODUCT_NAME_RA, PRODUCT_NAME_RA_INCLUDED, \
    PRODUCT_NAME_GOOD_STANDING, SUBSCRIPTION_INHERIT_PARENT_SETTING, SUBSCRIPTION_AUTO_RENEW_SETTING, PRODUCT_NAME_RA_RENEWAL, PRODUCT_NAME_AR_RENEWAL
from odoo.addons.cgs_entity.renewal_helper import generate_order_line_query

_logger = logging.getLogger(__name__)


class CgsAutoRenewal(models.Model):
    _name = 'cgs.auto.renewal'
    _description = 'Model to provide scheduled processes and actions related to generating and converting renewals ' \
                   'for subscription services'

    # Field to store what type of process was executed
    type = fields.Char()
    name = fields.Char(compute="_compute_name", required=False, readonly=True)

    @api.model
    def _convert_renewal_quotes(self, batch_size=None):
        '''
        Searches for renewal orders that have reached there auto convert date.  If a 'card on file' is available the
        process will
            1. Charge the card on file
            2. Send the order confirmation email
            3. Convert the quote to an order
            4. Create fulfillment tasks
            5. Create an invoice for the order

        :param batch_size: if specified only, limit the number of quotes to process to the batch_size
        :return:
        '''
        self = self.create({'type': 'Auto Renewal Quote Conversion'})
        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in map(int, config.get_param('cgs.scheduled_renewal_company_ids').split(','))]
        quotes_to_renew = self.env['sale.order'].search(
            [('company_id', 'in', company_ids_to_process), ('state', '=', 'sent'), ('auto_convert', '=', True), ('validity_date', '<', fields.Datetime.now())],
            limit=batch_size)

        for quote in quotes_to_renew:
            auto_charge = self.env['cgs.auto.charge'].create({'order_id': quote.id})

            auto_renewal_status = 'Failure'
            is_only_ra = self._is_quote_only_ra(quote)
            is_payment_done = False

            if not self._is_unit_status_active(quote):
                details = 'Unit status is not active'
            else:
                primary_contact = self._get_primary_contact(quote.entity_id)
                if primary_contact.email:
                    payment_token = auto_charge._get_default_payment_token()

                    if payment_token:
                        success = auto_charge._pay_quote(payment_token)
                        if success:
                            is_payment_done = True
                            auto_renewal_status = 'Success'
                            details = f'Successfully processed payment for order {quote.name}'
                        else:
                            details = f'Unknown error while processing payment for quote {quote.name}.  ' \
                                      f'Payment must be manually submitted for the quote'
                            if is_only_ra:
                                auto_renewal_status = 'Success'

                    else:
                        details = f'Unable to find payment token or payment token is not unique for quote {quote.name}.  ' \
                                  f'Payment must be manually submitted for the quote'
                        if is_only_ra:
                            auto_renewal_status = 'Success'
                else:
                    details = f'Unable to create quote for entity: {quote.entity_id.name}  Account: {quote.entity_id.account_id.name} does not contain a primary contact'

            if auto_renewal_status == 'Failure':
                self._save_result(quote.entity_id, 'Failure', details, units=None, order=quote)
            else:
                self.convert_quote_to_order(details, quote, is_payment_done)

    def convert_quote_to_order(self, details, quote, is_payment_done):
        quote.action_confirm()
        if not is_payment_done:
            quote._send_order_confirmation_mail()
        self._save_result(quote.entity_id, 'Success', details, units=None, order=quote)
        self.env.cr.commit()

    def _get_active_unit(self, entity, jurisdiction):
        for unit in entity.unit_ids:
            if unit._is_active() and unit.jurisdiction_id.name == jurisdiction:
                return unit
        return None

    # If unit is present check for status if active or not. Else if unit is not present after converting to order
    # unit gets created automatically so consider it as active and return True
    def _is_unit_status_active(self, quote):
        for line in quote.order_line:
            if line.jurisdiction_id and line.entity_id:
                entity = line.entity_id
                jurisdiction = line._get_juridsiction()
                unit = self.env['cgs.entity.unit'].search(
                    [('entity_id', '=', entity.id), ('jurisdiction_id', '=', jurisdiction.id)]
                )
                if unit:
                    if not unit._is_active():
                        return False
        return True

    def _is_quote_only_ra(self, quote):
        for line in quote.order_line:
            if line.product_template_id and line.product_template_id.id != self.env.ref(PRODUCT_NAME_RA).id:
                return False
        return True

    def _get_convert_date(self, date):
        '''
        If a date is passed in via automated action, then convert from string to date, otherwise default to 60 days
        from today
        :return: date on which quote should auto-convert
        '''
        if date:
            return datetime.strptime(date, '%Y-%m-%d')
        else:
            return fields.Datetime.now() + relativedelta(days=60)

    @api.model
    def _create_ra_ar_renewal_quotes(self, default_am_email, jurisdictions=None, convert_date=None,
                                     subscription_start_date=None, batch_size=None, send=False, dry_run=False,
                                     entity_types=None, product_name_ar=None,
                                     already_quoted_states=['draft', 'sent', 'sale', 'cancel']):
        '''
        Generates and emails RA subscription and optional AR & GSC quotes for subscriptions that
        will expire or are expired

        :param default_am_email: This email address will be used to retrieve a contact which will be the account manager
                                    associated with the quote. This will be used if there is no account manager
                                    associated with the account being quoted
        :param jurisdictions: Specific jurisdictions to quote, e.g. [DE].  All jurisdictions will be quoted if not set
        :param convert_date: Date at which point the quote should (attempt to) auto convert to order.
                             Defaults to today + 60 days if not set
        :param subscription_start_date: Start date for the subscription service being quoted.  Will attempt to calculate
                                        default if not specified
        :param batch_size: If specified, will limit the number of quotes generated to this amount
        :param send: If True, will email the quote after generated
        :param dry_run: If True, outputs renewals data for data validation or troubleshooting and does *not* create
                        quotes. If not specified, defaults to False.
        :return:
        '''

        self = self.create({'type': 'Auto Renewal Quote Creation'})
        count = 0
        unit_inactive_count = 0
        units = []
        orders_after_convert_date = []
        ignored_count = 0
        convert_date = self._get_convert_date(convert_date)
        default_am_id = self._get_default_am_id(default_am_email)
        today = fields.Datetime.now()
        dry_run_report_quotes = ''
        dry_run_report_ignored_already_quoted = ''
        dry_run_report_ignored_no_active_unit = ''

        if subscription_start_date:
            subscription_start_date = datetime.strptime(subscription_start_date, '%Y-%m-%d')

        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in map(int, config.get_param('cgs.scheduled_renewal_company_ids').split(','))]

        domain = [('company_id', 'in', company_ids_to_process),
                  ('order_id.state', 'in', ['sale', 'done']),
                  '|', ('product_template_id', '=', self.env.ref(PRODUCT_NAME_RA).id),
                  ('product_template_id.name', '=', PRODUCT_NAME_RA_INCLUDED)]

        if jurisdictions:
            domain += [('jurisdiction_id.name', 'in', jurisdictions)]

        if entity_types:
            domain += [('order_id.entity_id.entity_type', 'in', entity_types)]

        # subscriptions = self.env['sale.order.line'].search(domain).filtered('subscription_end_date')
        subscriptions = self.env['sale.order.line'].search(domain)

        if dry_run:
            # output csv data dump of result set for troubleshooting or data validation
            dry_run_report_quotes += f'[CRON AUTO RENEWAL - QUOTED] Running _create_ra_ar_renewal_quotes with dry run enabled. Parameters: default_am_email={default_am_email}, jurisdictions={jurisdictions}, convert_date={convert_date}, subscription_start_date={subscription_start_date}, batch_size={batch_size}, send={send}, dry_run={dry_run}, entity_types={entity_types}\n\n'
            dry_run_report_quotes += f'[CRON AUTO RENEWAL - QUOTED] company id,order id,order name,line id,order state,product name,subscription end date,jurisdiction,ar line\n'
            dry_run_report_ignored_already_quoted += f'[CRON AUTO RENEWAL - ALREADY QUOTED] Running _create_ra_ar_renewal_quotes with dry run enabled. Parameters: default_am_email={default_am_email}, jurisdictions={jurisdictions}, convert_date={convert_date}, subscription_start_date={subscription_start_date}, batch_size={batch_size}, send={send}, dry_run={dry_run}, entity_types={entity_types}\n\n'
            dry_run_report_ignored_already_quoted += f'[CRON AUTO RENEWAL - ALREADY QUOTED] company id,order id,order name,line id,order state,product name,subscription end date,jurisdiction\n'
            dry_run_report_ignored_no_active_unit += f'[CRON AUTO RENEWAL - NO ACTIVE UNIT] Running _create_ra_ar_renewal_quotes with dry run enabled. Parameters: default_am_email={default_am_email}, jurisdictions={jurisdictions}, convert_date={convert_date}, subscription_start_date={subscription_start_date}, batch_size={batch_size}, send={send}, dry_run={dry_run}, entity_types={entity_types}\n\n'
            dry_run_report_ignored_no_active_unit += f'[CRON AUTO RENEWAL - NO ACTIVE UNIT] company id,order id,order name,line id,order state,product name,subscription end date,jurisdiction\n'

        for line in subscriptions:
            if not batch_size or count < batch_size:
                unit = self._get_active_unit(line.entity_id, line.jurisdiction_id.name)
                if unit and unit.ra == 'Y' and unit.id not in units:
                    units.append(unit.id)

                if unit and unit.ra == 'Y':
                    # Check to see if the expired subscription has already been quoted or reordered
                    quote = line.search([('order_id.state', 'in', already_quoted_states),
                                         ('entity_id', '=', line.entity_id.id),
                                         ('jurisdiction_id.name', '=', line.jurisdiction_id.name),
                                         ('product_template_id', '=', self.env.ref(PRODUCT_NAME_RA).id),
                                         ('order_id.create_date', '>', line.order_id.create_date)]
                                        , limit=1)

                    if not quote:
                        # check if the unit has a current AR subscription.  If so include this
                        # as an order line item otherwise it will be an optional line item
                        ar_line = line.search([('order_id.state', 'in', ['sale', 'done']),
                                               ('subscription_end_date', '>', today),
                                               ('entity_id', '=', line.entity_id.id),
                                               ('jurisdiction_id.name', '=', line.jurisdiction_id.name),
                                               ('product_template_id', 'in', [
                                                   self.env.ref(PRODUCT_NAME_AR).id,
                                                   self.env.ref(PRODUCT_NAME_AR_OPT_IN).id
                                               ])
                                               ], limit=1)

                        ar_optional = False if ar_line else True

                        if datetime.combine(line.subscription_end_date, time()) <= convert_date:
                            if not dry_run:
                                order = self._create_renewal_quote(line.entity_id, [unit], convert_date,
                                                                   subscription_start_date, default_am_id, ar_optional,
                                                                   send, product_name_ar=product_name_ar )
                            else:
                                dry_run_report_quotes += f'[CRON AUTO RENEWAL - QUOTED] {line.company_id.id},{line.order_id.id},{line.order_id.name},{line.id},{line.order_id.state},{line.product_template_id.name},{line.subscription_end_date},{line.jurisdiction_id.name},{ar_line}\n'
                            count += 1
                        else:
                            if line.order_id.name not in orders_after_convert_date:
                                orders_after_convert_date.append(line.order_id.name)
                    else:
                        # if quote in subscriptions:
                        ignored_count += 1
                        if dry_run:
                            dry_run_report_ignored_already_quoted += f'[CRON AUTO RENEWAL - ALREADY QUOTED] {line.company_id.id},{line.order_id.id},{line.order_id.name},{line.id},{line.order_id.state},{line.product_template_id.name},{line.subscription_end_date},{line.jurisdiction_id.name}\n'
                        _logger.info(
                            'Unit in jurisdiction: %s for entity: %s: has already been quoted for RA '
                            'subscription.  Ignoring this unit in auto quote generation process',
                            quote.jurisdiction_id, quote.entity_id.name)
                else:
                    if dry_run:
                        dry_run_report_ignored_no_active_unit += f'[CRON AUTO RENEWAL - NO ACTIVE UNIT] {line.company_id.id},{line.order_id.id},{line.order_id.name},{line.id},{line.order_id.state},{line.product_template_id.name},{line.subscription_end_date},{line.jurisdiction_id.name}\n'
                    unit_inactive_count += 1
            else:
                _logger.info("Renewal batch size %s limit reached", batch_size)
                break
        if dry_run:
            _logger.info(dry_run_report_quotes)
            _logger.info(dry_run_report_ignored_already_quoted)
            _logger.info(dry_run_report_ignored_no_active_unit)
        _logger.info(f'Renewal Counts - Active RA Units: {len(units)}, Subscriptions Processed: {len(subscriptions)}, '
                     f'New Quotes: {count}, Already Quoted (ignored): {ignored_count}, '
                     f'No Active Units (ignored): {unit_inactive_count}, '
                     f'End Date After Convert Date (ignored): {len(orders_after_convert_date)}')

    @api.model
    def _create_ra_ar_renewal_orders_for_all_accounts(self, jurisdictions=None, entity_types=None, batch_size=None,
                                                      dry_run=False, subscription_end_date_start=None,
                                                      subscription_end_date_end=None, already_quoted_states=None):
        """
        Generates and emails RA subscription and optional AR & GSC quotes for subscriptions that
        will expire or are expired
        :param jurisdictions: Specific jurisdictions to renew, e.g. [DE].  All jurisdictions will be renewed if not set
        :param entity_types: Specific entity_types to renew, e.g. [LLC].  All entity_types will be renewed if not set
        :param batch_size: If specified, will limit the number of renewals generated to this amount
        :param dry_run: If True, outputs renewals data for data validation or troubleshooting and does *not* create
                        quotes. If not specified, defaults to False.
        :param subscription_end_date_start: If not passed first day of next month
        :param subscription_end_date_end: If not passed last day of next month
        :param already_quoted_states: It will only consider orders in those states as renewed quote/order.
        :return:
        """
        if already_quoted_states is None:
            already_quoted_states = ['draft', 'sent', 'sale', 'cancel']
        self = self.create({'type': 'Auto Renewal Order Creation'})

        config = self.env['ir.config_parameter'].sudo()
        companies_id = [i for i in map(int, config.get_param('cgs.scheduled_renewal_company_ids_for_all').split(','))]
        companies_email = config.get_param('cgs.scheduled_renewal_company_email_for_all').split(',')

        count = already_renewed_count = non_auto_renew = inactive_count = 0
        dry_run_report_quotes = dry_run_report_ignored = ''
        if dry_run:
            # output csv data dump of result set for troubleshooting or data validation
            dry_run_report_quotes += f'[CRON AUTO RENEWAL - QUOTED] Running _create_ra_ar_renewal_orders_for_invoiced_accounts with dry run enabled. Parameters: jurisdictions={jurisdictions}, entity_types={entity_types}, batch_size={batch_size}, dry_run={dry_run}\n\n'
            dry_run_report_quotes += f'[CRON AUTO RENEWAL - QUOTED] company id,order id,line id,order state,product name,subscription end date,jurisdiction,ar line\n'
            dry_run_report_ignored += f'[CRON AUTO RENEWAL - IGNORED] Running _create_ra_ar_renewal_orders_for_invoiced_accounts with dry run enabled. Parameters: jurisdictions={jurisdictions}, entity_types={entity_types}, batch_size={batch_size}, dry_run={dry_run}\n\n'
            dry_run_report_ignored += f'[CRON AUTO RENEWAL - IGNORED] company id,order id,line id,order state,product name,subscription end date,jurisdiction,order created,ignore reason\n'
        ra_units = []
        ar_units = []

        if subscription_end_date_start and subscription_end_date_end:
            subscription_end_date_start = datetime.strptime(subscription_end_date_start, '%Y-%m-%d').date()
            subscription_end_date_end = datetime.strptime(subscription_end_date_end, '%Y-%m-%d').date()
        else:
            # Get the first and last day of next month
            subscription_end_date_start = date.today() + relativedelta(months=1, day=1)
            subscription_end_date_end = date.today() + relativedelta(months=2, day=1, days=-1)

        cr = registry(self._cr.dbname).cursor()
        try:
            for i in range(len(companies_id)):
                account_dictionary = {}
                company_id = companies_id[i]
                # converting am email into am id. This function also validates the input am email
                company_email = self._get_default_am_id(companies_email[i])
                self = self.with_company(company_id)
                domain = [('order_id.state', 'in', ['sale', 'done']),
                          ('company_id', '=', company_id),
                          ('subscription_end_date', '>=', subscription_end_date_start),
                          ('subscription_end_date', '<=', subscription_end_date_end),
                          ('sub_renewal_default', 'in',
                           [SUBSCRIPTION_INHERIT_PARENT_SETTING[0], SUBSCRIPTION_AUTO_RENEW_SETTING[0]]),
                          ('state', 'in', ['sale', 'done']),
                          ('is_renewal_quoted', '=', False),
                          ('fulfillment_workflow_id.status', '!=', 'cancelled'),
                          ('product_uom_qty', '>', 0),
                          ('product_template_id.subscription_type', '!=', 'none')]
                if jurisdictions:
                    domain += [('jurisdiction_id.name', 'in', jurisdictions)]
                if entity_types:
                    domain += [('order_id.entity_id.entity_type', 'in', entity_types)]

                subscriptions = self.env['sale.order.line'].search(domain)

                for line in subscriptions:
                    renewal_settings = line.order_id.ordered_for_id.get_account_renewal_settings(
                        account_dictionary=account_dictionary)

                    if line.sub_renewal_default == SUBSCRIPTION_AUTO_RENEW_SETTING[0]:
                        renewal_settings['sub_renewal_default'] = SUBSCRIPTION_AUTO_RENEW_SETTING[0]

                    if renewal_settings['sub_renewal_default'] != SUBSCRIPTION_AUTO_RENEW_SETTING[0]:
                        non_auto_renew += 1
                        if dry_run:
                            reason = 'Not auto-renew'
                            dry_run_report_ignored += f'[CRON AUTO RENEWAL - IGNORED] {line.company_id.id},{line.order_id.name},{line.item_number},{line.order_id.state},{line.product_template_id.name},{line.subscription_end_date},{line.jurisdiction_id.name},{line.order_id.create_date},{reason}\n'
                        continue

                    if not batch_size or count < batch_size:
                        unit = self._get_active_unit(line.entity_id, line.jurisdiction_id.name)

                        if not unit:
                            inactive_count += 1
                            if dry_run:
                                reason = 'No active unit'
                                dry_run_report_ignored += f'[CRON AUTO RENEWAL - IGNORED] {line.company_id.id},{line.order_id.name},{line.item_number},{line.order_id.state},{line.product_template_id.name},{line.subscription_end_date},{line.jurisdiction_id.name},{line.order_id.create_date},{reason}\n'
                            continue

                        if line.product_template_id._is_ra() and unit.id not in ra_units:
                            product = self.env.ref(PRODUCT_NAME_RA_RENEWAL)
                            ra_units.append(unit.id)
                        elif line.product_template_id._is_ar() and unit.id not in ar_units:
                            product = self.env.ref(PRODUCT_NAME_AR_RENEWAL)
                            ar_units.append(unit.id)
                        else:
                            if dry_run:
                                reason = 'Product unknown'
                                dry_run_report_ignored += f'[CRON AUTO RENEWAL - IGNORED] {line.company_id.id},{line.order_id.name},{line.item_number},{line.order_id.state},{line.product_template_id.name},{line.subscription_end_date},{line.jurisdiction_id.name},{line.order_id.create_date},{reason}\n'
                            continue
                        # Check to see if the expired subscription has already been quoted or reordered
                        quote = line.search([('order_id.state', 'in', already_quoted_states),
                                             ('entity_id', '=', line.entity_id.id),
                                             ('jurisdiction_id.name', '=', line.jurisdiction_id.name),
                                             ('product_template_id', '=', product.id),
                                             ('order_id.create_date', '>', line.order_id.create_date)],
                                            limit=1)
                        if not quote:
                            if not dry_run:
                                account_manager = self._get_am_id(line.entity_id, company_email)
                                entity = line.entity_id
                                order = self._create_quote_for_all(entity, unit, line, account_manager, product.name, unit)
                                if order:
                                    _logger.info(
                                        'Renewal quote: %s created for entity: %s',
                                        order.name, entity.name)
                                    # send quotation
                                    if renewal_settings['billing_method'] == 'CC':
                                        sent = self._send_quotation_for_all(order, entity, unit, )
                                        if sent:
                                            self._save_result(entity, 'Success', f'Quote {order.name} created and sent', order=order)
                                    line.is_renewal_quoted = True
                                    cr.commit()
                            else:
                                dry_run_report_quotes += f'[CRON AUTO RENEWAL - QUOTED] {line.company_id.id},{line.order_id.name},{line.item_number},{line.order_id.state},{line.product_template_id.name},{line.subscription_end_date},{line.jurisdiction_id.name}\n'
                        else:
                            already_renewed_count += 1
                            if dry_run:
                                reason = f'already quoted - {quote.order_id.name} on {quote.order_id.create_date}'
                                dry_run_report_ignored += f'[CRON AUTO RENEWAL - IGNORED] {line.company_id.id},{line.order_id.name},{line.item_number},{line.order_id.state},{line.product_template_id.name},{line.subscription_end_date},{line.jurisdiction_id.name},{line.order_id.create_date},{reason}\n'
                            else:
                                line.is_renewal_quoted = True
                                cr.commit()
                                _logger.info(
                                    'Unit in jurisdiction: %s for entity: %s: has already been quoted: %s.'
                                    'Ignoring this unit in auto quote generation process & marking it as already quoted',
                                    quote.jurisdiction_id.name, quote.entity_id.name, quote.order_id.name)
                        count += 1
                    else:
                        _logger.info("Renewal batch size %s limit reached", batch_size)
                        break
                else:
                    continue
                break
        except Exception as e:
            cr.rollback()
            _logger.info(f'exception creating subscription renewal quote - {e}')
        finally:
            cr.close()
        if dry_run:
            _logger.info(dry_run_report_quotes)
            _logger.info(dry_run_report_ignored)
        _logger.info(
            f'Renewal Counts - RA Units: {len(ra_units)}, AR units: {len(ar_units)}, '
            f'New Quotes: {count}, Already Quoted (ignored): {already_renewed_count}, Renewal Settings not auto-renew '
            f'(ignored): {non_auto_renew}, Inactive (ignored): {inactive_count}')

    def _create_quote_for_all(self, entity, units, subscription, account_manager, product_name, unit):
        values = {
            'partner_id':subscription.order_id.partner_id.id or '',
            'ordered_for_id': subscription.order_id.ordered_for_id.id or '',
            'entity_id': entity.id or '',
            'company_id': subscription.order_id.company_id.id or '',
            'user_id': account_manager.id or '',
            'matter_number': subscription.order_id.matter_number or '',
            'partner_webhook_url': subscription.order_id.partner_webhook_url or '',
            'partner_shipping_ids': Command.set(
                subscription.order_id.partner_shipping_ids.ids
            ),
            'partner_shipping_cc_ids': Command.set(
                subscription.order_id.partner_shipping_cc_ids.ids
            ),
            'partner_invoice_ids': Command.set(
                subscription.order_id.partner_invoice_ids.ids
            ),
            'partner_invoice_id': subscription.order_id.partner_invoice_id.id,
            'partner_shipping_id': subscription.order_id.partner_shipping_id.id,
        }

        if values.get('partner_id'):
            if subscription.order_id.ordered_for_id.property_product_pricelist:
                values['pricelist_id'] = subscription.order_id.ordered_for_id.property_product_pricelist.id
            if subscription.order_id.ordered_for_id.property_payment_term_id:
                values['payment_term_id'] = subscription.order_id.ordered_for_id.property_payment_term_id.id

        if subscription.subscription_end_date:
            values['subscription_start_type'] = 'specific_date'
            values['subscription_end_type'] = 'specific_date'
            values['subscription_start_date'] = subscription.subscription_end_date + relativedelta(days=1)
            values['subscription_end_date'] = subscription.subscription_end_date + relativedelta(years=1)
            values['validity_date'] = subscription.subscription_end_date
            values['auto_convert'] = True

        quote = self.env['sale.order'].create(values)
        if quote:
            quote._create_order_line(product_name, entity, unit.jurisdiction_id)
            self._save_result(entity, 'Success', f'Quote {quote.name} created', order=quote)

            # Create copy of filing info record
            old_filing_info = subscription.order_id.filing_info_id
            values = {
                'alternative_name': old_filing_info.alternative_name,
                'veteran_owned': old_filing_info.veteran_owned,
                'llc_members': old_filing_info.llc_members,
                'naics_code': old_filing_info.naics_code,
                'responsible_party': old_filing_info.responsible_party,
            }
            quote.filing_info_id.write(values)

            # Create copy of governance records
            for old_governance in subscription.order_id.governance_ids:
                values = {
                    'order_id': quote.id,
                    'company_id': old_governance.company_id.id,
                    'entity_id': old_governance.entity_id.id,
                    'account_id': old_governance.account_id.id,
                    'partner_id': old_governance.partner_id.id,
                    'address': old_governance.address,
                    'name': old_governance.name,
                    'appointment_type': old_governance.appointment_type,
                    'title': old_governance.title,
                }
                self.env['cgs.entity.governance'].create(values)

            return quote
        details = f'Unable to create quote for entity: {entity.name}  Account: {entity.account_id.name} does not contain a primary contact'
        self._save_result(entity, 'Failure', details, units)
        return None

    def _send_quotation_for_all(self, quote, entity, units):
        quote.ensure_one()
        if quote.primary_contact_id.email:
            quote.send_quotation_mail(is_renewal_cron=True)
            quote.state = 'sent'
            return True
        else:
            details = f'Unable to email quote: {quote.name}  Contact: {quote.primary_contact_id.name} does not have email defined.'
            self._save_result(entity, 'Failure', details, units, quote)
            return False

    @api.model
    def _create_imported_renewal_quotes(self, entity_types, default_am_email, jurisdiction=None, convert_date=None,
                                        subscription_start_date=None,
                                        batch_size=None, send=False, max_account_entities=None,
                                        exclude_domestic_corp=True):
        '''
        Generates and emails RA subscription and optional AR & GSC quotes for imported entities.

        :param entity_types: list of entity types to quote
        :param default_am_email: This email address will be used to retrieve a contact which will be the account manager
                                    associated with the quote. This will be used if there is no account manager
                                    associated with the account being quoted
        :param jurisdiction: Specific jurisdiction to quote, e.g. DE.  All jurisdictions will be quoted if not set
        :param convert_date: Date at which point the quote should (attempt to) auto convert to order.
                             Defaults to today + 60 days if not set
        :param subscription_start_date: Start date for the subscription service being quoted.  Will attempt to calculate
                                        default if not specified
        :param batch_size: If specified, will limit the number of quotes generated to this amount
        :param send: If True, will email the quote after generated
        :param max_account_entities: If specified will not generate renewal quotes if an account has a higher entity count
        :param exclude_domestic_corp: If True units with corp entity type will be excluded if filing type is not foreign
        :return:
        '''

        self = self.create({'type': 'Auto Renewal Quote Creation'})
        count = 0
        convert_date = self._get_convert_date(convert_date)
        default_am_id = self._get_default_am_id(default_am_email)

        if subscription_start_date:
            subscription_start_date = datetime.strptime(subscription_start_date, '%Y-%m-%d')

        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in map(int, config.get_param('cgs.scheduled_renewal_company_ids').split(','))]
        for entity in self.env['cgs.entity'].search(
                [('company_id', 'in', company_ids_to_process), ('status', '=', 'active'),
                 ('entity_type', 'in', entity_types)],
                order='account_id'):

            if not batch_size or count < batch_size:
                if not max_account_entities or entity.account_id.entity_count <= max_account_entities:
                    for unit in entity.unit_ids:
                        units_to_quote = []

                        # legacy id indicates imported unit
                        if unit.status == 'active' and unit.legacy_id:
                            if exclude_domestic_corp and entity._is_corp() and unit.filing_type != 'foreign':
                                _logger.debug("Ignoring domestic corp unit %s in jurisdiction %s for renewal quote",
                                              unit, unit.jurisdiction_id)
                            else:
                                # If specific jurisdiction is not sent in parameters, include all jurisdictions
                                if not jurisdiction or jurisdiction == unit.jurisdiction_id.code:

                                    # only create renewal quotes for active units that have not already been quoted
                                    subscriptions = unit._get_subscriptions(include_quote=True, ra_only=True)

                                    if len(subscriptions) == 0:
                                        units_to_quote.append(unit)
                                    else:
                                        _logger.info(
                                            'Unit in jurisdiction: %s for entity: %s: has already been quoted for RA '
                                            'subscription.  Ignoring this unit in auto quote generation process',
                                            unit.jurisdiction_id, entity.name)
                        else:
                            _logger.debug("Ignoring unit %s in jurisdiction %s for renewal quote", unit,
                                          unit.jurisdiction_id)

                        if units_to_quote:
                            order = self._create_renewal_quote(entity, units_to_quote, convert_date,
                                                               subscription_start_date, default_am_id, ar_optional=True,
                                                               send=False)

                            count += 1
                else:
                    _logger.info(f'Account {entity.account_id.name} has more than {max_account_entities} entities.  '
                                 f'Renewal quote for entity {entity.name} must be created manually')
            else:
                _logger.info("Renewal batch size %s limit reached", batch_size)
                return

    def _create_renewal_quote(self, entity, units, convert_date, subscription_start_date,
                              default_am_id, ar_optional=True, send=False, product_name_ar=None):

        if not product_name_ar:
            product_name_ar = self.env.get_record_name_by_xml_id(PRODUCT_NAME_AR)

        account_manager = self._get_am_id(entity, default_am_id)

        order = self._create_quote(entity, units, convert_date, subscription_start_date, account_manager)

        if order:
            for unit in units:
                order._create_order_line(self.env.get_record_name_by_xml_id(PRODUCT_NAME_RA), entity, unit.jurisdiction_id)
                order._create_order_line(product_name_ar, entity, unit.jurisdiction_id, optional=ar_optional)
                order._create_order_line(PRODUCT_NAME_GOOD_STANDING, entity, unit.jurisdiction_id, optional=True)

            if send:
                sent = self._quotation_send(order, entity, order=order)
                if sent:
                    self._save_result(entity, 'Success', f'Quote {order.name} created and sent', order=order)
            else:
                self._save_result(entity, 'Success', f'Quote {order.name} created', order=order)

            self.env.cr.commit()

        return order

    def _create_quote(self, entity, units, convert_date, subscription_start_date, account_manager):

        primary, billing = self._get_contacts(entity)

        # if we don't find at least one contact that can be considered primary, then quote cannot be generated
        if len(primary) > 0:

            values = {'partner_id': primary[0], 'ordered_for_id': entity.account_id.id,
                      'partner_invoice_ids': [*set(primary + billing)], 'partner_shipping_ids': primary,
                      'entity_id': entity.id, 'order_line': [], 'user_id': account_manager.id}
            if convert_date:
                values['validity_date'] = convert_date
                values['auto_convert'] = True

            if subscription_start_date:
                # relativedelta will account for leap year, important since DE corps start on 3/1
                subscription_end_date = subscription_start_date + relativedelta(years=1, days=-1)
                values['subscription_start_date'] = subscription_start_date
                values['subscription_end_date'] = subscription_end_date
                values['subscription_start_type'] = 'specific_date'
                values['subscription_end_type'] = 'specific_date'

            return self.env['sale.order'].create(values)

        else:
            details = f'Unable to create quote for entity: {entity.name}  Account: {entity.account_id.name} does not contain a primary contact'
            self._save_result(entity, 'Failure', details, units)
            return None

    def _compute_name(self):
        for record in self:
            record.name = record.id

    def _get_contacts(self, entity):
        account = entity.account_id

        contacts = account.child_ids.filtered(lambda c: c.cgs_type == 'contact')

        if len(contacts) == 1:
            # if account only has 1 contact, use this as primary and billing contact
            primary = [contacts[0].id]
            billing = []

        else:
            # if account has more than 1 contact, search  for tagged
            primary = account._get_primary_contacts().ids
            billing = account._get_billing_contacts().ids

        return primary, billing

    def _get_am_id(self, entity, default_am_id):
        am = entity.account_id.user_id
        return am if am and am.login != 'admin' else default_am_id

    def _get_default_am_id(self, default_am_email):
        default_am_id = self.env['res.users'].search([('login', '=', default_am_email)])
        return default_am_id.ensure_one()

    def _quotation_send(self, quote, entity, units):
        quote.ensure_one()
        if quote.partner_id.email:
            template_id = quote._find_mail_template()
            result = quote.with_context(force_send=True).message_post_with_template(
                template_id,
                composition_mode='comment',
                email_layout_xmlid="mail.mail_notification_paynow")
            quote.state = 'sent'
            return True
        else:
            details = f'Unable to email quote: {quote.name}  Contact: {quote.partner_id.name} does not have email defined.'
            self._save_result(entity, 'Failure', details, units, quote)
            return False

    def _save_result(self, entity, result, details, units=None, order=None):
        self.env['cgs.automation.result']._save_result(self.type, entity, result, details, units, order)

    def _get_primary_contact(self, entity):
        account = entity.account_id
        contacts = account.child_ids.filtered(lambda c: c.cgs_type == 'contact')
        if len(contacts) == 1:
            primary = contacts[0]
        else:
            primary = account._get_primary_contacts()

        return primary

    def _fix_de_subs_date(self):
        quotes_to_update = self.env['sale.order'].search(
            [('auto_convert', '=', True), ('state', '=', 'sale')])
        today_date = date.today()
        for quote in quotes_to_update:
            self._update_order_subs_date(quote)
            for line in quote.order_line:
                if line.product_template_id == self.env.ref(PRODUCT_NAME_RA) or line.product_template_id == self.env.ref(PRODUCT_NAME_AR):
                    line_jurisdiction = line._get_juridsiction()
                    if line_jurisdiction:
                        if line_jurisdiction.code == 'DE':
                            for unit in line.entity_id.unit_ids:
                                if unit.jurisdiction_id.code == 'DE':
                                    self._update_order_subs_date(line)

    def _update_order_subs_date(self, record):
        today_date = date.today()
        to_change = False
        if record.subscription_start_date:
            if record.subscription_start_date.month != 1 or \
                    record.subscription_start_date.day != 1 or \
                    record.subscription_start_date.year != 2023:
                to_change = True
                record.subscription_start_date = record.subscription_start_date.replace(month=1,
                                                                                        day=1,
                                                                                        year=today_date.year)
        if record.subscription_end_date:
            if record.subscription_end_date.month != 12 or \
                    record.subscription_end_date.day != 12 or \
                    record.subscription_end_date.year != 2023:
                to_change = True
                record.subscription_end_date = record.subscription_end_date.replace(month=12,
                                                                                    day=31,
                                                                                    year=today_date.year)
        if to_change:
            record.write({
                'subscription_start_date': record.subscription_start_date,
                'subscription_end_date': record.subscription_end_date
            })

    @api.model
    def _convert_renewal_quotes_for_all(self, batch_size=None, dry_run=False,
                                        expiration_date_start=None, expiration_date_end=None):
        """
        Converts the auto-renewal quotes into an order. If the implied billing method is `CC`, create an invoice and
        email it to the primary + billing contacts of the order.
        :param batch_size: If specified, will limit the number of renewals generated to this amount
        :param dry_run: If True, outputs renewals data for data validation or troubleshooting and does *not* create
                        quotes. If not specified, defaults to False.
        :param expiration_date_start: If not passed first day of current month
        :param expiration_date_end: If not passed last day of current month
        :return:
        """
        self = self.create({'type': 'Auto Renewal Quote Conversion And Invoicing'})
        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in
                                  map(int, config.get_param('cgs.scheduled_renewal_company_ids_for_all').split(','))]

        if expiration_date_start and expiration_date_end:
            date_start = datetime.strptime(expiration_date_start, '%Y-%m-%d').date()
            date_end = datetime.strptime(expiration_date_end, '%Y-%m-%d').date()
        else:
            # Get the first and last day of current month
            date_start = date.today() + relativedelta(day=1)
            date_end = date.today() + relativedelta(months=1, day=1, days=-1)

        domain = generate_order_line_query(env=self.env,company_ids=company_ids_to_process, order_state=['draft', 'sent'],
                                           date_start=date_start, date_end=date_end)
        quotes_to_renew = self.env['sale.order.line'].search(domain)

        dry_run_report = ''
        account_dictionary = {}
        count = 0
        fulfillment_workflows = []
        if dry_run:
            dry_run_report += f'[CRON AUTO RENEWAL - CONVERSION] Running _convert_subscription_renewal_quotes_to_order_and_invoice with dry run enabled. Parameters: companies={company_ids_to_process}, batch_size={batch_size}, dry_run={dry_run}\n\n'
            dry_run_report += f'[CRON AUTO RENEWAL - CONVERSION] company id,order id,order name,has RA,has AR,billing method\n'
        cr = registry(self._cr.dbname).cursor()
        try:
            for quote in quotes_to_renew:
                if not quote.order_id.primary_contact_id or not quote.order_id.primary_contact_id.email:
                    _logger.warning(
                        f'Unable to convert renewal quote for quote: {quote.order_id.name}, Either no contact available or contact does not have email defined.')
                    continue
                if batch_size and count >= batch_size:
                    break

                renewal_settings = quote.order_id.ordered_for_id.get_account_renewal_settings(
                                                                       account_dictionary=account_dictionary)
                billing_method = renewal_settings['billing_method']
                if not dry_run:
                    quote.order_id.write({
                        'partner_order_id': 'req_'+quote.order_id.name
                    })
                    quote.order_id.action_confirm()

                    fulfillment_workflow = quote.fulfillment_workflow_id or None
                    if fulfillment_workflow:
                        fulfillment_workflows.append(fulfillment_workflow)

                    self._save_result(quote.order_id.entity_id, 'Success', 'description', units=None, order=quote.order_id)
                    if billing_method == 'CC':
                        quote.order_id._create_invoices_for_renewals(final=True)
                        for move in quote.order_id.invoice_ids:
                            if move.state != 'draft':
                                move.send_invoice_mail(is_renewal_cron=True)

                    count += 1
                    cr.commit()
                else:
                    dry_run_report += f'[CRON AUTO RENEWAL - CONVERSION] {quote.order_id.company_id.id},{quote.order_id.id},{quote.order_id.name}, {billing_method}\n'
                    count += 1
        except Exception as e:
            cr.rollback()
            _logger.info(f'exception converting renewal quote to order - {e}')
        finally:
            cr.close()
        if dry_run:
            _logger.info(dry_run_report)

        if len(fulfillment_workflows) > 0:
            for fulfillment_workflow in fulfillment_workflows:
                fulfillment_workflow.send_notification_to_partner(event='order-confirmed')
                if fulfillment_workflow.order_id.external_status == 'Complete':
                    fulfillment_workflow.send_notification_to_partner(event='complete')
