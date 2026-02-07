import json
from odoo import models, fields, api
from odoo.addons.cgs_partner_integration.const import AUTOGRAF_CONST
from odoo.addons.cgs_autograph_integration.const import API_URLS, STATUSES_MAPPING, RESUBMIT_LABEL_MAPPING


class CgsFulfillmentWorkflow(models.Model):
    _inherit = 'cgs.fulfillment.workflow'

    is_error_screenshot_present = fields.Boolean(default=False)

    bot_status = fields.Char(compute="_get_bot_status")
    evidence_status = fields.Char(compute="_get_bot_status")
    resubmit_button_label = fields.Char(compute="_get_bot_status")

    def _get_bot_status(self):
        data = self.env["cgs.bot.api"].get_cache('bot_status')
        statuses = json.loads(data)
        for record in self:
            bot_status_val = 'N/A'
            evidence_status_val = 'N/A'
            resubmit_button_label_val = 'Bot N/A'
            jurisdiction = record.entity_unit_id.jurisdiction_id
            entity_type = record.entity_id.entity_type
            if jurisdiction:
                jurisdiction = AUTOGRAF_CONST.get('states', {}).get(jurisdiction.code, None)
            else:
                jurisdiction = 'ALL'

            if entity_type:
                entity_type = entity_type.upper()
            else:
                entity_type = 'AUTOMATION'

            if record.product_template_id.is_formation():
                product_key = 'FORMATION'
            elif record.product_template_id._is_ein():
                jurisdiction = 'ALL'
                entity_type = 'ALL'
                product_key = 'EIN'
            elif record.product_template_id._is_coa():
                product_key = 'COA'
            elif record.product_template_id._is_ar_automation_filing_products():
                product_key = 'ANNUAL_REPORT'
            elif record.product_template_id._is_cogs():
                product_key = 'COGS'
            elif record.product_template_id._is_ir():
                product_key = 'INITIAL_REPORT'
            elif record.product_template_id.is_qualification():
                product_key = 'FQ'
            elif record.product_template_id._is_kit():
                jurisdiction = 'ALL'
                entity_type = 'ALL'
                product_key = 'KIT_DOCUMENTS'
            elif record.product_template_id._is_wcl():
                jurisdiction = 'ALL'
                entity_type = 'ALL'
                product_key = 'WRITTEN_CONSENT_LETTER'
            else:
                product_key = None

            service = statuses.get(product_key, None)
            evidence_service = statuses.get('EVIDENCE', {}).get(product_key, None)

            if service:
                bot_status = service.get(jurisdiction, {}).get(entity_type.upper(), "N/A")
                bot_status_val = STATUSES_MAPPING[bot_status]
                if record.product_template_id._is_kit():
                    resubmit_button_label_val = RESUBMIT_LABEL_MAPPING['kit']
                else:
                    resubmit_button_label_val = RESUBMIT_LABEL_MAPPING[bot_status]
            if evidence_service:
                evidence_status = evidence_service.get(jurisdiction, {}).get(entity_type.upper(), "N/A")
                evidence_status_val = STATUSES_MAPPING[evidence_status]
            record.bot_status = bot_status_val
            record.evidence_status = evidence_status_val
            record.resubmit_button_label = resubmit_button_label_val
