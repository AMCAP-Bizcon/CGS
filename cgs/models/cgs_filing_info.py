from odoo import api, fields, models

LIABILITY_SELECTION = [
    ('not_liable_for_debts', 'Shall not be liable for the debts, obligations, and liabilities of the company'),
    ('liable_for_all_debts', 'Shall be liable for all debts, obligations, and liabilities of the company'),
    ('liable_for_specific_debts', 'Shall be liable for specific debts, obligations, and liabilities of the company as stated below, and have consented in writing to the adoption of this provision or to be bound by this provision'),
]

class CgsFilingInfo(models.Model):
    _name = "cgs.filing.info"
    _description = "Filing Info"
    _inherit = ['mail.activity.mixin', 'mail.thread']
    _check_company_auto = True

    order_id = fields.Many2one('sale.order')

    company_id = fields.Many2one(related='order_id.company_id', string='Company', store=False, readonly=True)

    responsible_party = fields.Char(tracking=True)


    expected_employees = fields.Integer(string='Expected Number of Employees', tracking=True)

    llc_members = fields.Integer(string='Number of LLC Members', tracking=True)

    liability_of_members = fields.Selection(
                                        selection=LIABILITY_SELECTION,
                                        string='Liability of Members',
                                        tracking=True
                                        )
    custom_liability_of_members = fields.Text(string="Liability Information", tracking=True)

    veteran_owned = fields.Boolean(default=False, tracking=True)

    alternative_name = fields.Char(tracking=True)

    members_married = fields.Boolean(default=False, tracking=True)

    hire_within_twelve_months = fields.Boolean(default=False, string='Do you have, or do you expect to have, any '
                                                                     'employees who will receive Form W2 in the next '
                                                                     '12 months ? (Form W2 requires additional '
                                                                     'filings with IRS)', tracking=True)

    vehicle_55k_Pounds = fields.Boolean(default=False, string='Does your business own a highway motor vehicle with a '
                                                              'taxable gross weight of 55,000 pounds or more?',
                                        tracking=True)

    gambling = fields.Boolean(default=False, string='Does your business involve gambling / wagering ?', tracking=True)

    alcohol_tobacco_firearm = fields.Boolean(default=False, string='Does your business sell or manufacture alcohol, '
                                                                   'tobacco or firearms ?', tracking=True)

    file_form720 = fields.Boolean(default=False, string='Does your business need to file Form 720 (Quarterly Federal '
                                                        'Excise Tax Return)', tracking=True)

    highest_employee_count_next_twelve_months = fields.Integer(string='Expected Number of Employees', tracking=True)

    naics_code = fields.Char(string='Naics Code', tracking=True)

    multi_member_llc = fields.Boolean(default=False, string='Multi Member LLC', tracking=True)

    first_wages_date = fields.Char(string='First date wages/annuities were/will be paid? (Month / Year)?', readonly=False, tracking=True)

    agriculture_employees_count_next_twelve_months = fields.Integer(string='Agricultural Employee Count Next Twelve '
                                                                           'Months', tracking=True)

    other_employees_count_next_twelve_months = fields.Integer(string='Other Employees Count Next Twelve Months', tracking=True)

    is_employee_tax_liability_1000_dollars = fields.Boolean(default=False, string='Expected employment tax liability '
                                                                                  '$1,000 or less in a full calendar '
                                                                                  'year (January-December)',
                                                            tracking=True)

    is_w2_expected_in_next_twelve_months = fields.Boolean(default=False, string='Do you have, or do you expect to '
                                                                                'have, any employees who will receive '
                                                                                'Form W2 in the next 12 months ? ('
                                                                                'Form W2 requires additional filings '
                                                                                'with IRS)', tracking=True)

    workersCompensationOption = fields.Boolean(default=False, string='Is the business entity required to provide '
                                                                     'worker\'s compensation insurance', tracking=True)

    insuranceCompanyName = fields.Char(string='Insurance Company Name', tracking=True)

    policyNumber = fields.Char(string='Policy Number', tracking=True)

    dateCoverageBeganDate = fields.Date(string='Date Coverage Began Date', tracking=True)

    def get_filing_info(self):
        return {
            "naicsCode": self.naics_code if self.naics_code else "",
            "alternativeName": self.alternative_name if self.alternative_name else "",
            "hireWithinTwelveMonths": self.hire_within_twelve_months if self.hire_within_twelve_months else False,
            "vehicle55kPounds": self.vehicle_55k_Pounds if self.vehicle_55k_Pounds else False,
            "gambling": self.gambling if self.gambling else False,
            "veteranOwned": self.veteran_owned if self.veteran_owned else False,
            "alcoholTobaccoFirearm": self.alcohol_tobacco_firearm if self.alcohol_tobacco_firearm else False,
            "highestEmployeeCountNextTwelveMonths": self.highest_employee_count_next_twelve_months if self.highest_employee_count_next_twelve_months else 0,
            "memberCount": self.llc_members if self.llc_members else 0,
            "membersMarried": self.members_married if self.members_married else False,
            "multiMemberLLC": self.multi_member_llc if self.multi_member_llc else False,
            "firstWagesDate": self.first_wages_date if self.first_wages_date else "",
            "agricultureEmployeesCountNextTwelveMonths": self.agriculture_employees_count_next_twelve_months if self.agriculture_employees_count_next_twelve_months else 0,
            "otherEmployeesCountNextTwelveMonths": self.other_employees_count_next_twelve_months if self.other_employees_count_next_twelve_months else 0,
            "isEmployeeTaxLiability1000Dollars": self.is_employee_tax_liability_1000_dollars if self.is_employee_tax_liability_1000_dollars else False,
            "isW2ExpectedInNextTwelveMonths": self.is_w2_expected_in_next_twelve_months if self.is_w2_expected_in_next_twelve_months else False,
            "workersCompensationOption": self.workersCompensationOption if self.workersCompensationOption else False,
            "insuranceCompanyName": self.insuranceCompanyName if self.insuranceCompanyName else "",
            "policyNumber": self.policyNumber if self.policyNumber else "",
            "dateCoverageBeganDate": self.dateCoverageBeganDate.strftime('%Y-%m-%d') if self.dateCoverageBeganDate else "",
            "responsiblePartyName": self.responsible_party if self.responsible_party else ""
        }
