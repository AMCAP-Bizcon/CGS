import hashlib
import json
import logging
import time

import requests

from odoo import api, fields, models
from odoo.addons.cgs_autograph_integration.const import API_URLS

_logger = logging.getLogger(__name__)

THIRTEEN_MINUTES = 13 * 60


class ArRuleHash(models.Model):
    _name = 'ar.rule.hash'
    _description = 'AR Rule Hash for Change Detection'
    _order = 'jurisdiction, entity_type, filing_type'

    jurisdiction = fields.Char(
        string='Jurisdiction',
        required=True,
        index=True,
        help='Jurisdiction code in format COUNTRY_STATE (e.g., US_DE)'
    )
    entity_type = fields.Char(
        string='Entity Type',
        required=True,
        index=True,
        help='Entity type in uppercase (e.g., CORP, LLC)'
    )
    filing_type = fields.Char(
        string='Filing Type',
        required=True,
        index=True,
        help='Filing type in uppercase (e.g., DOMESTIC, FOREIGN)'
    )
    rule_md5 = fields.Char(
        string='Rule MD5 Hash',
        required=True,
        help='MD5 hash of the rule content for change detection'
    )
    rule_content = fields.Text(
        string='Rule Content',
        help='Full JSON content of the rule (for debugging purposes)'
    )
    last_updated = fields.Datetime(
        string='Last Updated',
        default=fields.Datetime.now,
        help='Timestamp when this rule hash was last updated'
    )

    _sql_constraints = [
        ('unique_rule_key', 'unique(jurisdiction, entity_type, filing_type)',
         'Rule must be unique per jurisdiction, entity type, and filing type combination.')
    ]

    @staticmethod
    def _parse_jurisdiction(jurisdiction):
        """Parse jurisdiction string into country and state codes.

        Args:
            jurisdiction: Jurisdiction string in format COUNTRY_STATE (e.g., US_DE)

        Returns:
            Tuple of (country_code, state_code) or (None, None) if invalid
        """
        jurisdiction_parts = jurisdiction.split('_', 1)
        if len(jurisdiction_parts) < 2:
            _logger.warning('Invalid jurisdiction format: %s', jurisdiction)
            return None, None
        return jurisdiction_parts[0], jurisdiction_parts[1]

    @staticmethod
    def _calculate_rule_md5(rule_dict):
        """Calculate MD5 hash of a rule dictionary.

        Args:
            rule_dict: Dictionary containing the rule data from ARC API

        Returns:
            MD5 hash string of the rule content
        """
        # Sort keys for consistent hashing
        rule_str = json.dumps(rule_dict, sort_keys=True)
        return hashlib.md5(rule_str.encode()).hexdigest()

    @api.model
    def _get_arc_api_config(self):
        """Get ARC API configuration from system parameters.

        Returns:
            Tuple of (base_url, api_key)
        """
        config = self.env['ir.config_parameter'].sudo()
        base_url = config.get_param('cgs_autograph_integration.arc_base_url')
        api_key = config.get_param('cgs_autograph_integration.arc_api_key')
        return base_url, api_key

    @api.model
    def _fetch_all_rules_from_arc(self):
        """Fetch all AR rules from ARC API.

        Returns:
            List of rule dictionaries or empty list on error
        """
        base_url, api_key = self._get_arc_api_config()

        if not base_url or not api_key:
            _logger.error('ARC API configuration missing. Please set arc_base_url and arc_api_key.')
            return []

        url = base_url + API_URLS['AR_DEADLINE_ALL_RULES']
        headers = {
            'Content-Type': 'application/json',
            'x-api-key': api_key
        }

        try:
            _logger.info('Fetching all AR rules from ARC API: %s', url)
            response = requests.get(url, headers=headers, timeout=60)
            response.raise_for_status()
            rules = response.json()
            _logger.info('Successfully fetched %d AR rules from ARC API', len(rules))
            return rules
        except requests.exceptions.RequestException as e:
            _logger.error('Error fetching AR rules from ARC API: %s', str(e))
            return []

    @api.model
    def _sync_ar_rules_from_arc(self, domain=None, update_units=True, time_limit=THIRTEEN_MINUTES):
        """
        Synchronizes AR rules from the ARC API.

        An internal method designed to fetch AR rules from ARC API, compare fetched rules with
        current database records, and update, add, or delete rules accordingly. The synchronization
        ensures rule consistency while logging changes and truncating operations if the time limit is exceeded.

        Arguments:
            domain (Optional[list]): A filter applied when updating associated units. Defaults to None.
            update_units (bool): Whether to trigger the update of associated units for new, changed,
                or deleted rules. Defaults to True.
            time_limit (float): Maximum time in seconds allowed for execution. Defaults to the value of
                `THIRTEEN_MINUTES`.

        Returns:
            dict: A dictionary summarizing the synchronization results. Contains the following keys:
                - 'new': Count of newly created rules.
                - 'changed': Count of updated rules.
                - 'unchanged': Count of rules that remained unchanged.
                - 'deleted': Count of rules deleted from the database due to their absence in the API.
                - 'errors': Count of errors encountered while processing rules.
        """
        start = time.time()

        results = {'new': 0, 'changed': 0, 'unchanged': 0, 'deleted': 0, 'errors': 0}

        if self.env['ir.config_parameter'].sudo().get_param('cgs_autograph_integration.disable_sync_ar_rules_from_arc'):
            _logger.warning('SYNC AR rules from ARC API disabled.')
            return results

        _logger.info('Fetching all AR rules from ARC API with domain: %r and update_units: %r', domain, update_units)

        rules = self._fetch_all_rules_from_arc()

        if not rules:
            _logger.warning('No rules fetched from ARC API. Skipping sync.')
            return results

        # Preload all existing rules in one query for performance
        existing_rules = {
            (r.jurisdiction, r.entity_type, r.filing_type): r
            for r in self.search([])
        }
        _logger.info('Loaded %d existing rule hashes from database', len(existing_rules))

        seen_rule_keys = set()

        for rule in rules:
            try:
                jurisdiction = rule.get('jurisdiction')
                entity_type = rule.get('entityType')
                filing_type = rule.get('filingType')

                if not all([jurisdiction, entity_type, filing_type]):
                    _logger.warning('Skipping rule with missing key fields: %s', rule)
                    results['errors'] += 1
                    continue

                # Calculate MD5 hash of the rule
                new_md5 = self._calculate_rule_md5(rule)

                # Lookup existing record from preloaded cache
                rule_key = (jurisdiction, entity_type, filing_type)
                seen_rule_keys.add(rule_key)
                existing = existing_rules.get(rule_key)

                if not existing:
                    # New rule - create record
                    new_rule = self.create({
                        'jurisdiction': jurisdiction,
                        'entity_type': entity_type,
                        'filing_type': filing_type,
                        'rule_md5': new_md5,
                        'rule_content': json.dumps(rule, indent=2),
                    })
                    # Mark the units for update
                    if update_units:
                        new_rule._update_units_for_rules("new", domain=domain)
                    results['new'] += 1
                    _logger.info(
                        'Created new rule hash: %s/%s/%s',
                        jurisdiction, entity_type, filing_type
                    )

                elif existing.rule_md5 != new_md5:
                    # Rule changed - update record and flag for unit update
                    existing.write({
                        'rule_md5': new_md5,
                        'rule_content': json.dumps(rule, indent=2),
                        'last_updated': fields.Datetime.now()
                    })
                    if update_units:
                        existing._update_units_for_rules("changed", domain=domain)
                    results['changed'] += 1
                    _logger.info('Rule changed: %s/%s/%s', jurisdiction, entity_type, filing_type)
                else:
                    # Rule unchanged
                    results['unchanged'] += 1
                    # do not commit on unchanged rules.
                    continue
                self.env.cr.commit()
            except Exception as e:
                _logger.error('Error processing rule %s: %s', rule, str(e))
                results['errors'] += 1
            if time_limit and (time.time() - start) > time_limit:
                _logger.info(f"_sync_ar_rules_from_arc truncated due to timelimit exceeded.")
                # trigger the same scheduled action to continue processing subscriptions
                self.env.ref("cgs_autograph_integration.action_cgs_sync_ar_rules_from_arc")._trigger()
                break
        else:
            # Handle rules that no longer exist in API (deleted rules)
            # Safeguard: Only delete if API returned a reasonable number of rules
            # to prevent mass deletion due to API issues
            missing_rule_keys = [key for key in existing_rules if key not in seen_rule_keys]

            if missing_rule_keys:
                # If more than 50% of existing rules are "missing", API might be having issues
                missing_ratio = len(missing_rule_keys) / len(existing_rules) if existing_rules else 0
                if missing_ratio > 0.5 and len(missing_rule_keys) > 10:
                    _logger.warning(
                        'Skipping deletion: %d of %d rules missing (%.1f%%). Possible API issue.',
                        len(missing_rule_keys), len(existing_rules), missing_ratio * 100
                    )
                else:
                    to_delete = self.browse([existing_rules[rule_key].id for rule_key in missing_rule_keys])
                    if update_units:
                        to_delete._update_units_for_rules("deleted", domain=domain)
                    results['deleted'] += len(to_delete)
                    to_delete.unlink()
                    _logger.info('Deleted rules no longer in API: %r', missing_rule_keys)

        _logger.info(
            'AR rule sync complete: %d new, %d changed, %d unchanged, %d deleted, %d errors',
            results['new'], results['changed'], results['unchanged'],
            results['deleted'], results['errors']
        )

        return results

    def _update_units_for_rules(self, update_type='changed', domain=None):
        """Update units affected by AR rule changes.

        Args:
            update_type: Type of update - 'changed', 'new', or 'deleted'
                - 'changed': Units with next_filing_date > today and fetch_new_filing_date = False
                - 'new': Units with ar_applicable = 'yes' (recalculate with new rule)
                - 'deleted': Units with ar_applicable = 'yes' (recalculate without deleted rule)

        Returns:
            Total number of units updated
        """
        units = self.env['cgs.entity.unit']
        base_domain = domain or []
        for rule in self:
            jurisdiction = rule.jurisdiction
            entity_type = rule.entity_type
            filing_type = rule.filing_type

            # Parse jurisdiction using helper method
            country_code, state_code = self._parse_jurisdiction(jurisdiction)
            if not country_code:
                continue

            # Build base domain for jurisdiction and type matching
            # Include status and registration_date filters to match existing cron logic
            domain = base_domain + [
                ('status', '=', 'active'),
                ('registration_date', '!=', False),
                ('jurisdiction_id.country_id.code', '=', country_code),
                ('jurisdiction_id.code', '=', state_code),
                # Case-insensitive comparison for entity_type and filing_type
                ('entity_type', '=ilike', entity_type),
                ('filing_type', '=ilike', filing_type),
            ]

            # Add specific filters based on update type
            if update_type == 'changed':
                # For changed rules: that have ar_applicable other than empty and unknown
                domain.extend([
                    ('fetch_new_filing_date', '=', False),
                    ('ar_applicable', 'not in', (False, 'unknown')),
                ])
            elif update_type == 'new':
                # For new rules: update units that have ar_applicable set to unknown
                domain.append(('ar_applicable', '=', 'unknown'))
            else:
                # For deleted rules: update units that already have ar_applicable set to yes
                domain.append(('ar_applicable', '=', 'yes'))
            units += units.search(domain)
        if units:
            # Unset ar_applicable to trigger recalculation by existing cron
            units.write({'ar_applicable': False})
        return len(units)
