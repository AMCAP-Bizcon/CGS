import json
import logging
import time
import requests
from collections import defaultdict

from odoo import models, fields

from odoo.addons.cgs.const import PRODUCT_NAME_AR_FILING_ONE_TIME, PRODUCT_NAME_AR_FROM_SUBS, PRODUCT_NAME_AR
from odoo.addons.cgs_autograph_integration.const import API_URLS

# TODO: make a global variable and reuse it everywhere.
THIRTEEN_MINUTES = 13 * 60

_logger = logging.getLogger(__name__)


class CgsEntityUnit(models.AbstractModel):
    _inherit = 'cgs.entity.unit'

    def _calculate_next_filing_date(self, domain=None, limit=None, offset=None, order='write_date', time_limit=THIRTEEN_MINUTES):
        """
        Updates the next filing date for a selection of units via the ARC API.

        This method interacts with the ARC API to update the next filing dates for units
        matching a given domain. It retrieves the units and sends data to the ARC API,
        updating each unit in the process. If the update process is configured to stop
        after a specific time limit, it may truncate its operation and log relevant
        information. It also processes and logs any errors that occur during the
        updating process.

        Parameters:
            domain (list or None): A domain filter that determines which units should
                                   be considered for updating. If None, the default
                                   domain is applied.
            limit (int or None): An optional limit to the number of units processed.
                                 If None, no limit is applied.
            offset (int or None): Specifies the starting position for the record
                                  selection. Defaults to None, meaning no offset is
                                  applied.
            order: (str, optional): Filing condition order. Defaults to 'write_date'.
                                    Sorting by 'write_date' lets us push back units that
                                    were recently updated, which could be failed previous intents.
            time_limit (float): A time limit in seconds for how long this method is
                                allowed to run. Defaults to the value of
                                THIRTEEN_MINUTES.

        Raises:
            None: This function does not explicitly raise exceptions.

        Returns:
            None: This function does not return any value.
        """
        start = time.time()
        if self.env['ir.config_parameter'].sudo().get_param('cgs_autograph_integration.disable_calculate_next_filing_date'):
            _logger.warning('SYNC AR rules from ARC API disabled.')
        errors = defaultdict(list)
        units = self._get_units_for_next_filing_date(domain=domain, limit=limit, offset=offset, order=order)
        _logger.info(f'Starting next filing date update for {len(units)} units')
        config = self.env['ir.config_parameter'].sudo()
        url = config.get_param('cgs_autograph_integration.arc_base_url') + API_URLS['AR_DEADLINE']
        headers = {'Content-Type': 'application/json',
                   'x-api-key': config.get_param('cgs_autograph_integration.arc_api_key')}
        count = 0
        truncated = False
        for unit in units:
            unit._update_next_filing_date_on_units(url, headers, errors)
            count += 1
            if time_limit and (time.time() - start) > time_limit:
                truncated = True
                break
        if errors:
            for code, errors in errors.items():
                _logger.error(f'Failed to fetch next filing date for {len(errors)} units with error code {code}')
        if truncated:
            _logger.info(f"_calculate_next_filing_date truncated, {count} next units where updated.")
            self.env.ref("cgs_autograph_integration.unit_next_filing_date_calculator")._trigger()
        _logger.info(f"_calculate_next_filing_date finished, {count} next units where updated.")

    def _get_units_for_next_filing_date(self, domain=None, limit=None, offset=None, order=None):
        """
        Retrieves active units eligible for processing next filing dates, based on given criteria.

        This method filters units based on their status, registration date, and specific AR filing
        conditions. It determines whether a unit should have its next filing date computed,
        either for updates or for initial calculations. Additional filtering is applied to ensure
        units with special fulfillment lines are excluded if their AR filing-related conditions are met.

        Args:
            domain (list, optional): Initial domain to filter units. Defaults to None.
            limit (int, optional): Maximum number of units to retrieve. Defaults to None.
            offset (int, optional): Number of units to skip when retrieving results. Defaults to None.
            order: (str, optional): Filing condition order. Defaults to 'write_date'.

        Returns:
            list: A list of eligible entity units for processing next filing dates.
        """
        domain = (domain or []) + [("status", "=", "active"), ("registration_date", "!=", False)]
        domain.extend([
            "|", "|",  # (case #1 OR case #2 OR case #3)
            # Case #1: new units - ar_applicable not set(calculating next filing date for first time)
            ("ar_applicable", "=", False),
            # Case #2: if unit has ar_applicable and next filing date is past due - pick first value from ar deadline
            "&",
            ("ar_applicable", "=", "yes"),
            ("next_filing_date", "<", fields.Date.today()),
            # We still need to exclude the units with active ar fulfillments
            # Case #3: if unit has ar_applicable, next filing date is not past due and fetch_new_filing_date = True
            "&", "&",
            ("ar_applicable", "=", "yes"),
            ("next_filing_date", ">=", fields.Date.today()),
            ("fetch_new_filing_date", "=", True),
        ])
        units = self.search(domain, order=order)
        _logger.info(f'Initial retrieval: {len(units)} units found for processing.')
        # Remove units which has ar filing products, due date is passed and fetch_new_filing_date is false.
        # These units will be updated when fetch_new_filing_date = True - covered in Case #2
        fulfillment_domain = [
            ("entity_unit_id.fetch_new_filing_date", "=", False),
            ("entity_unit_id.ar_applicable", "=", "yes"),
            ("entity_unit_id.next_filing_date", "<", fields.Date.today()),
            ("product_template_id", "in", [
                self.env.ref(PRODUCT_NAME_AR_FILING_ONE_TIME).id,
                self.env.ref(PRODUCT_NAME_AR_FROM_SUBS).id,
                self.env.ref(PRODUCT_NAME_AR).id
            ]),
            ("status", "!=", "cancelled")
        ]
        # Applying the missing conditions for the case #2.
        units -= self.env["cgs.fulfillment.workflow"].search(
            [("entity_unit_id", "in", units.ids)] + fulfillment_domain).entity_unit_id
        _logger.info(f'After applying special conditions (Case #2), {len(units)} units remain for processing.')
        offset = offset or 0
        return units[offset:offset + limit] if limit else units[offset:]

    def _update_next_filing_date_on_units(self, url, headers, errors):
        """
        Updates the next filing date for filing units based on their jurisdiction, entity type, and
        other attributes. The function communicates with an external service to fetch updated filing
        deadlines and applies changes to the units accordingly. In case of errors, logs the issues and
        tracks failed units.

        Args:
            url: The external API URL that provides filing date information.
            headers: Dictionary containing header information for the API request.
            errors: Dictionary to report error information.

        Returns:
            A dictionary containing failed units with their associated error messages.

        Raises:
            Exception: Captures and logs general errors during the request or updating process.
        """
        for unit in self:
            pick_second_date = unit.ar_applicable == 'yes' and unit.fetch_new_filing_date and unit.next_filing_date >= fields.Date.today()
            update_values = {'ar_applicable': False}
            params = {
                'jurisdiction': f'{unit.country_id.code}_{unit.jurisdiction_id.code}',
                'filingType': unit.filing_type.upper(),
                'entityType': unit.entity_type.upper(),
                'creationDate': unit.registration_date,
                'currentDate': fields.Date.context_today(unit)
            }
            if unit.filing_type == 'domestic':
                params['domesticCreationDate'] = unit.registration_date

            if unit.entity_id.fiscal_year_end_month:
                params["fiscalYearEndMonth"] = unit.entity_id.fiscal_year_end_month

            if unit.entity_id.fiscal_year_end_day:
                params["fiscalYearEndDay"] = unit.entity_id.fiscal_year_end_day
            try:
                response = requests.get(url, headers=headers, params=params, timeout=10)
                if response.status_code == 200:
                    ar_deadline = response.json()
                    update_values['fetch_new_filing_date'] = False
                    if ar_deadline.get('arFilingDeadlines', False):
                        update_values['ar_applicable'] = 'yes'
                        update_values['next_filing_date'] = ar_deadline['arFilingDeadlines'][
                            1 if pick_second_date else 0]
                        unit._onchange_next_filing_date()
                    elif ar_deadline.get('noAr', False):
                        update_values['ar_applicable'] = 'no'
                        update_values['next_filing_date'] = False
                elif response.status_code == 404:
                    error = f'Received 404 for {params}'
                    errors[response.status_code].append((error, unit, params))
                    _logger.error(error)
                    update_values['ar_applicable'] = 'unknown'
                    update_values['fetch_new_filing_date'] = False
                    update_values['next_filing_date'] = False
                else:
                    error_data = response.json()
                    errors[response.status_code].append((json.dumps(error_data), unit, params))
                    _logger.error(f'Received {response.status_code} for {params} - {error_data}')
            except Exception as error:
                errors[type(error).__name__].append((error, unit, params))
                _logger.exception(f'exception calculating next filing date for {params} - {error}')
            try:
                unit.update(update_values)
                self.env.cr.commit()
                _logger.info(f'next filing date updated for unit {unit.id} - {update_values}')
            except Exception as error:
                errors[type(error).__name__].append((error, unit, params))
                self.env.cr.rollback()
                _logger.exception(f'exception updating next filing date for unit {unit.id} - {error}')
        return errors
