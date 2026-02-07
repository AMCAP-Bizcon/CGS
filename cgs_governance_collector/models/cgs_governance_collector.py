import base64
import logging
from io import BytesIO

import json
import jsonpickle

import openpyxl

import requests

from odoo import models, fields
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class CgsGovernanceCollector(models.TransientModel):
    _name = "cgs.governance.collector"
    _description = "Service to provide collector application integration"

    state_file_number = fields.Char("State File Number")
    authorize_user_email_address = fields.Char(string="Email Address")
    jurisdiction = fields.Many2one('res.country.state', string='Jurisdiction', domain=[('country_id.name', '=', 'United States')])
    filing_year = fields.Selection([(str(num), str(num)) for num in range(2023, 2033)])
    status = fields.Selection([("DATA_ENTRY_INCOMPLETE", "Data entry incomplete"),
                               ("DATA_ENTRY_COMPLETE", "Data entry complete"),
                               ("FILING_IN_PROGRESS", "Filing in progress"),
                               ("FILING_COMPLETE", "Filing complete")])

    governance_excel_file = fields.Binary(string="Governance Excel File")

    def action_authorize_user(self):
        config = self.env['ir.config_parameter'].sudo()
        collector_url = config.get_param('cgs.governance_collector_api_private_base_url') + "/authorize-users"
        api_key = config.get_param('cgs.governance_collector_api_key')
        if not api_key:
            raise ValidationError('Please contact system administrator to define Governance Collector API Settings')

        headers = {'X-API-Key': api_key}

        data = {
            "stateFileNumber": self.state_file_number,
            "jurisdiction": self.jurisdiction.name,
            "filingYear": self.filing_year,
            "usersAuthorizedToUpdateData": [{"email": self.authorize_user_email_address}]
        }

        req = requests.post(collector_url, json=data, headers=headers)

        # HTTPError will be raised if request did not succeed
        req.raise_for_status()

        _logger.info(
            f'Collector API request body: {req.request.body}')

    def action_upload_governance(self):
        try:
            wb = openpyxl.load_workbook(
                filename=BytesIO(base64.b64decode(self.governance_excel_file)), read_only=True
            )
            ws = wb.active

            governance_data_list = []
            for record in ws.iter_rows(min_row=2, values_only=True):
                governance_data = GovernanceCollectorXlsxDataRow(record)
                if governance_data.stateFileNumber is None or governance_data.jurisdiction is None or governance_data.filingYear is None:
                    raise ValidationError("State file number, jurisdiction, and year are required for every record.")
                else:
                    governance_data_list.append(governance_data)

        except TypeError as e:
            raise ValidationError(u'ERROR: {}'.format(e))

        config = self.env['ir.config_parameter'].sudo()
        collector_url = config.get_param('cgs.governance_collector_api_private_base_url') + "/filing"

        print(collector_url)

        api_key = config.get_param('cgs.governance_collector_api_key')
        if not api_key:
            raise ValidationError('Please contact system administrator to define Governance Collector API Settings')

        headers = {'X-API-Key': api_key}

        for data in governance_data_list:

            serialized = jsonpickle.encode(data, unpicklable=False)
            j = json.loads(serialized)

            req = requests.post(collector_url, json=j, headers=headers)

            # HTTPError will be raised if request did not succeed
            req.raise_for_status()

            _logger.info(
                f'Collector API request body: {req.request.body}')

    def action_update_status(self):
        config = self.env['ir.config_parameter'].sudo()
        collector_url = config.get_param('cgs.governance_collector_api_private_base_url') + "/update-filing-status"
        api_key = config.get_param('cgs.governance_collector_api_key')
        if not api_key:
            raise ValidationError('Please contact system administrator to define Governance Collector API Settings')

        headers = {'X-API-Key': api_key}

        data = {
            "stateFileNumber": self.state_file_number,
            "jurisdiction": self.jurisdiction.name,
            "filingYear": self.filing_year,
            "status": self.status
        }

        req = requests.post(collector_url, json=data, headers=headers)

        # HTTPError will be raised if request did not succeed
        req.raise_for_status()

        _logger.info(
            f'Collector API request body: {req.request.body}')


class GovernanceCollectorXlsxDataRow:

    #Init from XLSX Row
    def __init__(self, row):

        self.filingYear = str(int(row[0])) if isinstance(row[0], float) else row[0]
        self.jurisdiction = row[1]
        self.stateFileNumber = str(int(row[2])) if isinstance(row[2], float) else row[2]
        self.unitName = row[3]
        self.entityType = row[4]
        self.authorizedPerson = row[5]
        self.authorizedPaymentAmount = row[6]
        if not (row[7] is None):
            self.usersAuthorizedToUpdateData = [GovernanceCollectorContactDetails(email=row[7])]
        self.externalAccountId = row[8]
        self.externalOrderId = row[9]
        self.externalEntityId = row[10]
        self.registeredAgentType = row[11]
        self.externalApplicationType = row[12]
        self.status = row[13]

        start_idx = 14
        end_idx = start_idx + GovernanceCollectorContactDetails.num_fields

        self.principalAddress = GovernanceCollectorContactDetails(*[row[i] for i in range(start_idx, min(len(row), end_idx))])

        officers = []
        directors = []

        #[0-3] are directors, [4-8] are officers
        for i in range(9):
            start_idx = end_idx
            end_idx = start_idx + GovernanceCollectorContactDetails.num_fields
            if start_idx < (len(row)) and row[start_idx] is not None:
                person = GovernanceCollectorContactDetails(*[row[i] for i in range(start_idx, min(len(row), end_idx))])
                officers.append(person) if i < 4 else directors.append(person)
        if len(officers) > 0:
            self.officers = officers
        if len(directors) > 0:
            self.directors = directors



class GovernanceCollectorContactDetails:

    num_fields = 12

    def __init__(self, firstName=None, lastName=None, title=None, companyName=None, addressLine1=None,
                 addressLine2=None, city=None, state=None, zip=None, country=None, phone=None, email=None):

        self.firstName = firstName
        self.lastName = lastName
        self.title = title
        self.companyName = companyName
        self.addressLine1 = addressLine1
        self.addressLine2 = addressLine2
        self.city = city
        self.state = state
        self.zip = str(int(zip)) if isinstance(zip, float) else zip
        self.country = country
        self.phone = str(int(phone)) if isinstance(phone, float) else phone
        self.email = email


