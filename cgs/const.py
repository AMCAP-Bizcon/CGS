import datetime

import pytz

CLIENT_PRICELIST_DISCOUNT_HELP_MSG = 'Discount Amount, this is a positive dollar amount that gets subtracted from the service fee.'
SERVICE_FEE_VALIDATION_MSG = 'Service fee must be greater than or equal to zero.'
TAT_VALIDATION_MSG = 'TAT must be greater than or equal to zero.'
COST_VALIDATION_MSG = 'Cost must be greater than or equal to zero.'
DISCOUNT_VALIDATION_MSG = 'Discount must be greater than or equal to zero.'
VARIANT_EXISTS_USER_ERROR_MSG = " of the variants you are trying to create already exist, \
please modify the attribute values you've selected and try again. The variants you tried to select that already exist: \n"
CRITERIA_ACCOUNT = [('cgs_type', '=', 'account')]
CRITERIA_CONTACT = "[('cgs_type', '!=', False), ('cgs_type', '=', 'contact')]"
CRITERIA_PAID_REFERRER = "[('cgs_type', '!=', False), ('cgs_type', '=', 'contact'),('parent_id.size', '=', 'paid_referrer')]"

NEW_ENTITY_SELECT_VAL = 'new_entity'

PRINCIPAL_ADDR_TYPE = 'principal'
MAILING_ADDR_TYPE = 'mailing'

FORMATION_ALREADY_PRESENT_MSG = 'Formation for this entity already present in this jurisdiction.'
FORMATION_NAME = 'Formation'

DOMESTIC_UNIT_EXISTS_MSG = 'There is already a domestic unit for this entity. Entities can only have one domestic unit.'
ENTITY_EXISTS_MSG = 'An entity with that name already exists. Note: you may continue with this name but beware that you could create a duplicate.'
ENTITY_EXISTS_TITLE = 'Warning: Entity Exists'

FILE_SIZE_WARN = 10485760  # 10 Mb
FILE_SIZE_WARN_MESSAGE = 'Evidence attachments larger than 10 Mb may need to be delivered manually. \
Please contact the account manager to coordinate evidence delivery.'
QUOTE_ALREADY_SENT_MSG = 'Are you sure you want to email this order? It has already been sent.'
QUOTE_VALID_DAYS = 60

JURISDICTION_ATTR_NAME = 'Jurisdiction'
FILING_SPEED_ATTR_NAME = 'Filing Speed'
ENTITY_TYPE_ATTR_NAME = 'Entity Type'
SUB_JURISDICTION_ATTR_NAME = 'Sub Jurisdiction'
JURISDICTION_TYPE_ATTR_NAME = 'Jurisdiction Type'

SUBSCRIPTION_AUTO_RENEW_SETTING = ('auto_renew', 'Auto-Renew')
SUBSCRIPTION_MANUAL_RENEW_SETTING = ('manual_renew', 'Manual Renewal')
SUBSCRIPTION_INHERIT_PARENT_SETTING = ('inherit_parent_setting', 'Inherit Parent Setting')
SUBSCRIPTION_DISABLED = ('disabled', 'Disabled')
SUBSCRIPTION_SETTINGS = {
    'auto_renew': 'Auto-Renew',
    'manual_renew': 'Manual Renewal',
    'inherit_parent_setting': 'Inherit Parent Setting',
    'disabled': 'Disabled',
}

MONTH_JAN = ('01', 'January')
MONTH_FEB = ('02', 'February')
MONTH_MAR = ('03', 'March')
MONTH_APR = ('04', 'April')
MONTH_MAY = ('05', 'May')
MONTH_JUN = ('06', 'June')
MONTH_JUL = ('07', 'July')
MONTH_AUG = ('08', 'August')
MONTH_SEP = ('09', 'September')
MONTH_OCT = ('10', 'October')
MONTH_NOV = ('11', 'November')
MONTH_DEC = ('12', 'December')
MONTHS_SELECTION = [MONTH_JAN, MONTH_FEB, MONTH_MAR, MONTH_APR, MONTH_MAY, MONTH_JUN,
                    MONTH_JUL, MONTH_AUG, MONTH_SEP, MONTH_OCT, MONTH_NOV, MONTH_DEC]

CANCEL_SUBSCRIPTION_SUCCESS = 'The subscription has been successfully identified. It has been set to Inactive, and its Renewal setting has been set to Disabled.'
CANCEL_SUBSCRIPTION_NOT_FOUND = 'The subscription could not be identified with the information supplied, please check the request and try again.'
CANCEL_SUBSCRIPTION_ERROR = 'The system encountered an unresolved error. Your subscription has not been canceled, please try again later.'
CANCEL_SUBSCRIPTION_MULTIPLE = 'The system found multiple subscriptions with the information supplied.'
CANCEL_SUBSCRIPTION_DELAYED = 'The subscription was successfully identified.  A renewal order has already been completed and paid for this subscription, and will be reviewed by the team.'
ALREADY_CANCELED_SUBSCRIPTION = 'The subscription has been identified successfully, but has already been set to disabled and canceled.'

FILING_SPEED_ROUTINE = 'Routine'

SEARCHABLE_PARTNER_FIELDS = [
    # account fields
    'name',
    'city',
    'state',
    'cgs_type',
    'company_id',
    'user_id',
    'create_date',
    'active',
    # contact fields
    'parent_id',
    'email',
    'phone',
    'mobile',
    'category_id',
]

INACTIVE_PARTNER_WARNING = 'It is not possible to create a quote for an inactive '
INACTIVE_PARTNER_WARNING_TITLE = 'Inactive Warning'

SUFFIX_SELECTIONS = [
    ('jr.', 'Jr.'),
    ('sr.', 'Sr.'),
    ('phd.', 'PhD.'),
    ('dr.', 'Dr.'),
    ('atty', 'Atty'),
    ('cpa', 'CPA'),
    ('ab', 'AB'),
    ('ba', 'BA'),
    ('ba hons', 'BA (Hons)'),
    ('bs', 'BS'),
    ('be', 'BE'),
    ('bfa', 'BFA'),
    ('btech', 'BTech'),
    ('llb', 'LLB'),
    ('bsc', 'BSc'),
    ('ma', 'MA'),
    ('ms', 'MS'),
    ('mfa', 'MFA'),
    ('llm', 'LLM'),
    ('mla', 'MLA'),
    ('mba', 'MBA'),
    ('msc.', 'MSc.'),
    ('meng', 'MEng'),
    ('jd', 'JD'),
    ('md', 'MD'),
    ('do', 'DO'),
    ('pharmd', 'PharmD'),
    ('dmin', 'DMin.'),
    ('edd', 'EdD.'),
    ('dphil', 'DPhil'),
    ('dba.', 'DBA.'),
    ('lld', 'LLD'),
    ('engd', 'EngD'),
    ('d.d.', 'D.D.'),
    ('ll.d.', 'LL.D.'),
    ('esq.', 'Esq.'),  # licensed atty not a knights apprentice
    ('csa', 'CSA'),
    ('ascap', 'ASCAP'),
    ('ca', 'CA'),
    ('cfa', 'CFA'),
    ('ms', 'MS'),
    ('cpl', 'CPL'),
    ('ceng', 'CEng'),
    ('aia', 'AIA'),
    ('riba', 'RIBA'),
    ('rpa', 'RPA'),
    ('pmp', 'PMP'),
    ('cisa', 'CISA'),
    ('cissp', 'CISSP'),
    ('cism', 'CISM'),
    ('dpt', 'DPT'),
]
ACCOUNT_DUPLICATION_WARNING = 'An account with that name and address combination already exists.'

NO_ORDER_LINES_WARNING_MSG = 'To set a quote to an order, the quote must have at least one line.'

QUOTE_NEEDS_PAYMENT_MULTIPLE_MSG = 'One or more of the selected quote(s) require immediate payment.  ' \
                                   'Please ensure they are marked paid before setting to order.'
QUOTE_NEEDS_PAYMENT_MSG = 'The selected quote requires immediate payment.  ' \
                          'Please ensure it is marked paid before setting to order.'

# CRITERIA_CONTACT = [('cgs_type', '!=', False), ('cgs_type', '!=', 'account'),'|', ('company_id', '=', False), ('company_id', '=', company_id), ('is_company', '=', False)]]

@staticmethod
def _get_criteria_contact(company_id):
    return [('cgs_type', '!=', False), ('cgs_type', '!=', 'account'), ('company_id', '=', company_id),
            ('is_company', '=', False)]


def log_chatter_to_model(self, model_id, model, msg):
    self.env['mail.message'].create({
        'res_id': model_id,
        'model': model,
        'message_type': 'comment',
        'body': msg
    })


def show_pop_up(self, title, description):
    created_popup = self.env['cgs.cpup'].create(
        {
            'description': description
        }
    )
    return {
        'name': title,
        'type': 'ir.actions.act_window',
        'view_mode': 'form',
        'res_model': 'cgs.cpup',
        'res_id': created_popup.id,
        'target': 'new'
    }


def convert_dt_to_utc(local_timestamp_str, local_tz):
    input_datetime = datetime.datetime.strptime(local_timestamp_str, '%m/%d/%Y %H:%M:%S')
    local_datetime = local_tz.localize(input_datetime, is_dst=None)
    utc_dt = local_datetime.astimezone(pytz.utc)
    return utc_dt


def get_current_user_timezone(self):
    context = self._context
    current_uid = context.get('uid')
    user = self.env['res.users'].browse(current_uid)
    return user['tz']


def model_instance_with_name_exists(self, model_name, name):
    instance_with_same_name = self.env[model_name].search([('name', '=', name)], limit=1)
    if instance_with_same_name:
        return True
    return False


ORDER_LINE_MAX_QTY = 100

#product templates referred by xml id
PRODUCT_NAME_AR = 'cgs.product_template_managed_annual_report_service_state_fee'
PRODUCT_NAME_AR_RENEWAL = 'cgs.product_template_managed_annual_report_renewal_fee_only'
PRODUCT_NAME_RA_RENEWAL = 'cgs.product_template_registered_agent_service_renewal'
PRODUCT_NAME_RA = 'cgs.product_template_registered_agent_service'
PRODUCT_NAME_AR_OPT_IN = 'cgs.product_template_managed_annual_report_service_fee_only'
PRODUCT_NAME_AR_FILING_ONE_TIME = 'cgs.product_template_annual_report_one_time'
PRODUCT_NAME_AR_FROM_SUBS = 'cgs.product_template_managed_annual_report_filing_state_fee_only'
PRODUCT_NAME_AR_MANAGED_ONE_TIME = 'cgs.product_template_managed_annual_report_one_time'
PRODUCT_NAME_MANAGED_AR_RENEWAL = 'cgs.product_template_managed_annual_report_renewal_service_state_fee'
PRODUCT_NAME_CHANGE_OF_AGENT = 'cgs.product_template_change_of_registered_agent'
PRODUCT_NAME_REINSTATEMENT = 'cgs.product_template_reinstatement'

#Product Template Unique IDs
PRODUCT_ID_FORMATION = 'cgs.product_template_formation'
PRODUCT_ID_QUALIFICATION = 'cgs.product_template_qualification'
PRODUCT_ID_COGS = 'cgs.product_template_good_standing_certificate'
PRODUCT_ID_FAA_SPECIAL_REPRESENTATION = 'cgs.product_template_faa_special_representation'
PRODUCT_ID_SPECIAL_AGENT_DEPT_OF_INSURANCE = 'cgs.product_template_special_agent_service_dept_of_insurance'
PRODUCT_ID_SPECIAL_AGENT_SERVICE_FMCSA = 'cgs.product_template_special_agent_service_fmcsa'
PRODUCT_ID_CONTRACT_AGENTS = 'cgs.product_template_contract_agent_services'
PRODUCT_ID_MERGER = 'cgs.product_template_merger'

PRODUCT_NAME_FORMATION = 'Formation'
PRODUCT_NAME_QUALIFICATION = 'Qualification'
PRODUCT_NAME_RA_INCLUDED = 'Registered Agent Service - Included with Filing'
PRODUCT_NAME_RA_PAST_DUE = 'Registered Agent Service - Past Due'
PRODUCT_NAME_AR_ONE_TIME = 'Annual Report Filing Service - One Time Filing'
PRODUCT_NAME_DBA_REGISTRATION = 'DBA Registration'
PRODUCT_NAME_PUBLICATION = 'Publication Service'
PRODUCT_NAME_DBA_SEARCH = 'DBA Search'
PRODUCT_NAME_SEAL = 'Seal'
PRODUCT_NAME_S_CORP = 'S Corp'
PRODUCT_NAME_COA = 'Change of Registered Agent'
PRODUCT_NAME_IR = 'Initial Report Service'
PRODUCT_NAME_WCL = 'Written Consent Letter'
PRODUCT_NAME_DISSOLUTION_OR_CANCELLATION = 'Dissolution or Cancellation'
PRODUCT_ID_DISSOLUTION_OR_CANCELLATION = 'cgs.product_template_dissolution_or_cancellation'
PRODUCT_NAME_WITHDRAWAL = 'Withdrawal'
PRODUCT_ID_WITHDRAWAL = 'cgs.product_template_withdrawal'

PRODUCT_NAME_KIT_ELECTRONIC = 'Kit Electronic'
PRODUCT_NAME_KIT_DOMESTIC = 'Kit Domestic'
PRODUCT_NAME_KIT_DOMESTIC_EXPRESS = 'Kit Domestic Express'
PRODUCT_NAME_KIT_INTERNATIONAL = 'Kit International'

PRODUCT_NAME_EIN_DOMESTIC = 'EIN'
PRODUCT_NAME_EIN_INTERNATIONAL = 'EIN International'

PRODUCT_NAME_GOOD_STANDING = 'Good Standing Certificate'
PRODUCT_NAME_GOOD_STANDING_LONG_FORM = 'Good Standing Long Form'
PRODUCT_NAME_CERTIFIED_COPY = 'Certified Copy'
PRODUCT_NAME_CERTIFIED_COPY_INCLUDED = 'Certified Copy - Included with Filing'
PRODUCT_NAME_APOSTILLE = 'Apostille/Legalization Service'
PRODUCT_NAME_NOTARIZED_AFFIDAVIT = 'Notarized Affidavit'

PRODUCT_NAME_CERTIFICATE_OF_INCUMBENCY = 'Certificate of Incumbency'
PRODUCT_NAME_CERTIFICATE_OF_FACT = 'Certificate of Fact'
PRODUCT_NAME_NAME_RESERVATION = 'Name Reservation'
PRODUCT_NAME_RESTATED_FORWARD = 'Restated Forward'
PRODUCT_NAME_REGULAR_COPY = 'Regular Copy'
PRODUCT_NAME_REGULAR_COPY_HISTORY = 'Regular Copy History'
PRODUCT_NAME_CERTIFIED_HISTORY = 'Certified History'

PRODUCT_NAME_BOAT_CLASS_1_1_YEAR = 'Boat Class 1 - 1 Year'
PRODUCT_NAME_BOAT_CLASS_1_3_YEAR = 'Boat Class 1 - 3 Year'

PRODUCT_NAME_BOAT_CLASS_2_1_YEAR = 'Boat Class 2 - 1 Year'
PRODUCT_NAME_BOAT_CLASS_2_3_YEAR = 'Boat Class 2 - 3 Year'

PRODUCT_NAME_BOAT_CLASS_3_1_YEAR = 'Boat Class 3 - 1 Year'
PRODUCT_NAME_BOAT_CLASS_3_3_YEAR = 'Boat Class 3 - 3 Year'

PRODUCT_NAME_BOAT_CLASS_4_1_YEAR = 'Boat Class 4 - 1 Year'
PRODUCT_NAME_BOAT_CLASS_4_3_YEAR = 'Boat Class 4 - 3 Year'

PRODUCT_NAME_BOAT_CLASS_A_1_YEAR = 'Boat Class A - 1 Year'
PRODUCT_NAME_BOAT_CLASS_A_3_YEAR = 'Boat Class A - 3 Year'

PRODUCT_NAME_BOAT_COURIER_DOMESTIC = 'Courier Fee Domestic'
PRODUCT_NAME_BOAT_COURIER_INTERNATIONAL = 'Courier Fee International'

PRODUCT_CATEGORY_NAME_ADJUSTMENT = 'Adjustment'

PRODUCT_NAME_COPY_OF_ARTICLES_OF_FORMATION = "Copy of Articles of Formation"

PRODUCT_NAME_UCC_SEARCH_RESULTS_REPORT = "UCC Search Results Report"

PRODUCTS_WITH_OWNERSHIP = [PRODUCT_NAME_COA, FORMATION_NAME, PRODUCT_NAME_QUALIFICATION, PRODUCT_NAME_AR_FILING_ONE_TIME]

PRODUCT_NAME_AUDIT = 'cgs.product_template_audit'

MULTIPLE_DISPLAY_TEXT = ' (Multiple)'

HAAG_COUNTRIES = [
    'Andorra',
    'Argentina',
    'Armenia',
    'Australia',
    'Austria',
    'Bahamas',
    'Belgium',
    'Belize',
    'Bosnia and Herzegovina',
    'Brazil',
    'Bulgaria',
    'Burkina Faso',
    'Canada',
    'Chile',
    'Colombia',
    'Costa Rica',
    'Croatia',
    'Cyprus',
    'Czech Republic',
    'Denmark',
    'Dominican Republic',
    'Ecuador',
    'El Salvador',
    'Estonia',
    'Fiji',
    'Finland',
    'France',
    'Germany',
    'Greece',
    'Guatemala',
    'Honduras',
    'Hong Kong',
    'Hungary',
    'Iceland',
    'Ireland',
    'Israel',
    'Italy',
    'Jamaica',
    'Japan',
    'Latvia',
    'Lithuania',
    'Luxembourg',
    'Macau',
    'Malta',
    'Mauritius',
    'Mexico',
    'Monaco',
    'Montenegro',
    'Morocco',
    'Netherlands',
    'New Zealand',
    'Norway',
    'Panama',
    'Paraguay',
    'Peru',
    'Poland',
    'Portugal',
    'Romania',
    'Saint Kitts and Nevis',
    'San Marino',
    'Serbia',
    'Singapore',
    'Slovakia',
    'Slovenia',
    'South Africa',
    'South Korea',
    'Spain',
    'Sri Lanka',
    'Sweden',
    'Switzerland',
    'Thailand',
    'Trinidad and Tobago',
    'Turkey',
    'Ukraine',
    'United Kingdom',
    'Uruguay',
    'Venezuela',
    'Zimbabwe',
]

# Phone number is not required.
# Phone number must be 10-30 characters.
# Phone number can containe only digits, spaces, and the following characters: '+ext().-'
VALIDATION_REGEX_PHONE = r'[^\d\.\+ext()\- ]'
# International Zip is any combination of alphanumeric characters, spaces, hyphens, and question marks
VALIDATION_REGEX_ZIP = r'^[a-zA-Z0-9\-\?\s]+$'


UCC_PRODUCTS = [
    "Certified State UCC Search",
    "Certified UCC, Tax Liens, & Judgement Search",
    "Plain State UCC Search",
    "Local Level (County) - UCC Search",
    "Local Level (County) - State/Federal Tax Liens / Judgments",
    "Civil Court Search - Plaintiff & Defendant",
    "Civil Court Search - Defendant Only",
    "Family Court - 10 years",
    "Case Retrieval",
    "File UCC-1",
    "File UCC-3",
    "FBN Search",
    "FBN Filing"
]

UCC_ADDONS = [
    "Certificate of Good Standing - on Search Term",
    "Annual Report - pull Latest Report",
    "Copy of Articles of Formation",
    "Additional Owners"
]

UCC_PRODUCTS_EXCLUDED_FROM_SERVICE = [
                                         "UCC Search Results Report"
                                     ] + UCC_ADDONS

UCC_FILING_PRODUCTS = [
    "File UCC-1",
    "File UCC-3",
    "FBN Filing"
]

TIMEFRAME_SELECTION = [('5', '5 Years'), ('10', '10 Years')]

MERGE_EVIDENCE_EVENT = "merge-evidence"
UCC_SEARCH_RESULTS_REPORT_PRODUCT = "UCC Search Results Report"

UCC_RESULTS_REPORT_EXCLUDED_PRODUCTS = [
                                           "Case Retrieval",
                                           "File UCC-1",
                                           "File UCC-3",
                                           "FBN Filing",
                                           "UCC Copy",
                                       ] + UCC_PRODUCTS_EXCLUDED_FROM_SERVICE

UCC_PRODUCTS_WITH_NO_FILING = [
    PRODUCT_NAME_UCC_SEARCH_RESULTS_REPORT,
    "UCC Copy"
] + UCC_PRODUCTS_EXCLUDED_FROM_SERVICE

MECHANIC_LIENS_NAMES = ["mechanics lien", "mechanic lien"]

FBN_SEARCH_NAMES = ["fbn search"]

BANKRUPTCY_NAMES = ["bankruptcy"]

ENTITY_UNIT_STATUS_PENDING = ('pending', 'Pending')
ENTITY_UNIT_STATUS_ABANDONED = ('abandoned', 'Abandoned')
ENTITY_UNIT_STATUS_ACTIVE = ('active', 'Active')
ENTITY_UNIT_STATUS_AGENT_RESIGNATION = ('agent_resignation', 'Agent Resignation')
ENTITY_UNIT_STATUS_DISSOLVED_VOLUNTARILY = ('dissolved_voluntarily', 'Dissolved Voluntarily')
ENTITY_UNIT_STATUS_DISSOLVED_ADMINSTRATIVELY = ('dissolved_administratively', 'Dissolved Administratively')
ENTITY_UNIT_STATUS_MERGED = ('merged', 'Merged')
ENTITY_UNIT_STATUS_NEW_AGENT_COMPETITOR = ('new_agent_competitor', 'New Agent Competitor')
ENTITY_UNIT_STATUS_NEW_AGENT_SELF = ('new_agent_self', 'New Agent Self')
ENTITY_UNIT_STATUS_NONPAYMENT = ('nonpayment', 'Nonpayment')
ENTITY_UNIT_STATUS_SOLD_NEW_AGENT = ('sold_new_agent', 'Sold - New Agent')
ENTITY_UNIT_STATUS_WITHDRAWN = ('withdrawn', 'Withdrawn')
ENTITY_UNIT_STATUS_CLOSED = ('closed', 'Closed')
ENTITY_UNIT_STATUS_CANCELLED = ('cancelled', 'Cancelled')

ENTITY_UNIT_STATUSES = [ENTITY_UNIT_STATUS_PENDING,
                        ENTITY_UNIT_STATUS_ABANDONED,
                        ENTITY_UNIT_STATUS_ACTIVE,
                        ENTITY_UNIT_STATUS_AGENT_RESIGNATION,
                        ENTITY_UNIT_STATUS_DISSOLVED_VOLUNTARILY,
                        ENTITY_UNIT_STATUS_DISSOLVED_ADMINSTRATIVELY,
                        ENTITY_UNIT_STATUS_MERGED,
                        ENTITY_UNIT_STATUS_NEW_AGENT_COMPETITOR,
                        ENTITY_UNIT_STATUS_NEW_AGENT_SELF,
                        ENTITY_UNIT_STATUS_NONPAYMENT,
                        ENTITY_UNIT_STATUS_SOLD_NEW_AGENT,
                        ENTITY_UNIT_STATUS_WITHDRAWN,
                        ENTITY_UNIT_STATUS_CLOSED,
                        ENTITY_UNIT_STATUS_CANCELLED]

EVIDENCE_TYPE_FORMATION = ('formation', 'Formation')
EVIDENCE_TYPE_QUALIFICATION = ('qualification', 'Qualification')
EVIDENCE_TYPE_DISSOLUTION = ('dissolution', 'Dissolution')
EVIDENCE_TYPE_WITHDRAW = ('withdraw', 'Withdraw')
EVIDENCE_TYPE_AMENDMENT = ('amendment', 'Amendment')
EVIDENCE_TYPE_AMENDMENT_RESTATED = ('amended_restated', 'Amended & Restated')
EVIDENCE_TYPE_CHANGE_OF_AGENT = ('change_of_agent', 'Change of Agent')
EVIDENCE_TYPE_REGISTERED_AGENT_SERVICE = ('register_agent_service', 'Registered Agent Service')
EVIDENCE_TYPE_REGISTERED_AGENT_SERVICE_FILING = ('register_agent_service_filing', 'Registered Agent Service-Included with Filing')
EVIDENCE_TYPE_CONVERSION = ('conversion', 'Conversion')
EVIDENCE_TYPE_MERGER = ('merger', 'Merger')
EVIDENCE_TYPE_RE_DOMESTICATION= ('re_domestication', 'Re-Domestication')
EVIDENCE_TYPE_INITIAL_REPORT_SERVICE = ('initial_report', 'Initial Report Service')
EVIDENCE_TYPE_ANNUAL_REPORT= ('annual_report', 'Annual Report')
EVIDENCE_TYPE_DBA_REGISTRATION= ('dba_registration', 'DBA Registration')
EVIDENCE_TYPE_DBA_RENEWAL = ('dba_renewal', 'DBA Renewal')
EVIDENCE_TYPE_DBA_PUBLICATION= ('dba_publication', 'DBA Publication')
EVIDENCE_TYPE_DBA_AMENDMENT= ('dba_amendment', 'DBA Amendment')
EVIDENCE_TYPE_DBA_CANCELLATION= ('dba_cancellation', 'DBA Cancellation')
EVIDENCE_TYPE_PUBLICATION_SERVICE= ('publication', 'Publication Service')
EVIDENCE_TYPE_EIN_CONFIRMATION= ('ein_confirmation', 'EIN Confirmation')
EVIDENCE_TYPE_GOOD_STANDING_CERTIFICATE= ('good_standing_certificate', 'Good Standing Certificate')
EVIDENCE_TYPE_UCC_FILING= ('ucc_filing', 'UCC Filing')
EVIDENCE_TYPE_UCC_SEARCH= ('ucc_search', 'UCC Search')
EVIDENCE_TYPE_APOSTILLE= ('apostille', 'Apostille/Legalization')
EVIDENCE_TYPE_CERTIFICATE_COPIES= ('certified_copies', 'Certified Copies')
EVIDENCE_TYPE_REINSTATEMENT= ('reinstatement', 'Reinstatement')
EVIDENCE_TYPE_REINSTATEMENT_DOMESTIC= ('reinstatement_domestic', 'Reinstatement Domestic')
EVIDENCE_TYPE_BOAT_REGISTRATION= ('boat_registration', 'Boat Registration')
EVIDENCE_TYPE_WRITTEN_CONSENT_TO_ORGANIZE= ('written_consent_to_organize', 'Written Consent to Organize')
EVIDENCE_TYPE_OPERATING_AGREEMENT= ('operating_agreement', 'Operating Agreement')
EVIDENCE_TYPE_MEMBERSHIP_LEDGER= ('membership_ledger', 'Membership Ledger')
EVIDENCE_TYPE_SHARE_CERTIFICATE= ('share_certificate', 'Share certificates')
EVIDENCE_TYPE_BY_LAWS= ('by_laws', 'By - laws')
EVIDENCE_TYPE_STOCK_LEDGER= ('stock_ledger', 'Stock Ledger')
EVIDENCE_TYPE_KIT_DOMESTIC = ('kit_domestic', 'Kit Domestic')
EVIDENCE_TYPE_KIT_ELECTRONIC= ('kit_electronic', 'Kit Electronic')
EVIDENCE_TYPE_S_CORP = ('s_corp', 'S Corp')
EVIDENCE_TYPE_SERVICE_PROCESS_IMAGE = ('sop', 'Service of process Image')
EVIDENCE_TYPE_REGULAR_COPY = ('copy', 'Regular Copy')
EVIDENCE_TYPE_REGULAR_COPY_HISTORY = ('copy_history', 'Regular Copy History')
EVIDENCE_TYPE_STATE_COPY_FEE = ('state_copy_page_fee', 'State Copy / Page Fee')
EVIDENCE_TYPE_OTHER = ('other', 'Other')
EVIDENCE_TYPE_SS4 = ('ss4', 'SS4')
EVIDENCE_TYPE_AGENT_RESIGNATION = ('agent_resignation', 'Agent Resignation')
EVIDENCE_TYPE_AMENDED_ANNUAL_REPORT = ('amended_annual_report', 'Amended Annual Report')
EVIDENCE_TYPE_ANNUAL_REPORT_EXTENSION = ('annual_report_extension', 'Annual Report Extension')
EVIDENCE_TYPE_AUDIT_RESULTS = ('audit_results', 'Audit Results')
EVIDENCE_TYPE_BRING_DOWN = ('bring_down', 'Bring Down')
EVIDENCE_TYPE_BUSINESS_LICENSE = ('business_license', 'Business License')
EVIDENCE_TYPE_CERTIFICATE_OF_DESIGNATION = ('certificate_of_designation', 'Certificate of Designation')
EVIDENCE_TYPE_CERTIFICATE_OF_FACT = ('certificate_of_fact', 'Certificate of Fact')
EVIDENCE_TYPE_CERTIFICATE_OF_INCUMBENCY = ('certificate_of_incumbency', 'Certificate of Incumbency')
EVIDENCE_TYPE_PRE_CLEARANCE_SUBMISSION = ('pre_clearance_submission', 'Pre Clearance Submission')
EVIDENCE_TYPE_CLIENT_SERVICE_AGREEMENT = ('client_service_agreement', 'Client Service Agreement')
EVIDENCE_TYPE_COMMERCIAL_REGISTERED_AGENT_REG = ('commercial_registered_agent_reg', 'Commercial Registered Agent Reg.')
EVIDENCE_TYPE_COMMUNICATIONS_CONTACT_FORM = ('communications_contact_form', 'Communications Contact Form')
EVIDENCE_TYPE_WRITTEN_CONSENT = ('written_consent', 'Written Consent')
EVIDENCE_TYPE_CONTRACT_AGENT = ('contract_agent', 'Contract Agent')
EVIDENCE_TYPE_CORPORATE_DISCLOSURE = ('corporate_disclosure', 'Corporate Disclosure')
EVIDENCE_TYPE_CORRECTION = ('correction', 'Correction')
EVIDENCE_TYPE_DE_QUARTERLY_FRANCHISE_TAX_PAYMENT = ('de_quarterly_franchise_tax_payment', 'DE Quarterly Franchise Tax Payment')
EVIDENCE_TYPE_DESIGNATION = ('designation', 'Designation')
EVIDENCE_TYPE_DOI_FORM_12 = ('doi_form_12', 'DOI Form 12')
EVIDENCE_TYPE_DOMESTICATION = ('domestication', 'Domestication')
EVIDENCE_TYPE_INITIAL_LIST = ('initial_list', 'Initial List')
EVIDENCE_TYPE_LEI_CERTIFICATE = ('lei_certificate', 'LEI Certificate')
EVIDENCE_TYPE_LETTER_OF_CONSENT = ('letter_of_consent', 'Letter Of Consent')
EVIDENCE_TYPE_LICENSE = ('license', 'License')
EVIDENCE_TYPE_LICENSE_RESEARCH_PACKET = ('license_research_packet', 'License Research Packet')
EVIDENCE_TYPE_NAME_RESERVATION = ('name_reservation', 'Name Reservation')
EVIDENCE_TYPE_REVOCATION_OF_DISSOLUTION = ('revocation_of_dissolution', 'Revocation of Dissolution')
EVIDENCE_TYPE_STATE_TAX_REGISTRATION = ('state_tax_registration', 'State Tax Registration')
EVIDENCE_TYPE_STATEMENT_OF_AUTHORITY = ('statement_of_authority', 'Statement of Authority')
EVIDENCE_TYPE_TITLE_SEARCH = ('title_search', 'Title Search')
EVIDENCE_TYPE_TRANSLATION = ('translation', 'Translation')
EVIDENCE_TYPE_UCC_COPIES = ('ucc_copies', 'UCC Copies')

EVIDENCE_TYPE_STATUSES = [
    EVIDENCE_TYPE_AMENDMENT,
    EVIDENCE_TYPE_AMENDMENT_RESTATED,
    EVIDENCE_TYPE_ANNUAL_REPORT,
    EVIDENCE_TYPE_APOSTILLE,
    EVIDENCE_TYPE_BOAT_REGISTRATION,
    EVIDENCE_TYPE_BY_LAWS,
    EVIDENCE_TYPE_CERTIFICATE_COPIES,
    EVIDENCE_TYPE_CHANGE_OF_AGENT,
    EVIDENCE_TYPE_CONVERSION,
    EVIDENCE_TYPE_DBA_AMENDMENT,
    EVIDENCE_TYPE_DBA_CANCELLATION,
    EVIDENCE_TYPE_DBA_PUBLICATION,
    EVIDENCE_TYPE_DBA_REGISTRATION,
    EVIDENCE_TYPE_DBA_RENEWAL,
    EVIDENCE_TYPE_DISSOLUTION,
    EVIDENCE_TYPE_EIN_CONFIRMATION,
    EVIDENCE_TYPE_FORMATION,
    EVIDENCE_TYPE_GOOD_STANDING_CERTIFICATE,
    EVIDENCE_TYPE_INITIAL_REPORT_SERVICE,
    EVIDENCE_TYPE_KIT_DOMESTIC,
    EVIDENCE_TYPE_KIT_ELECTRONIC,
    EVIDENCE_TYPE_MEMBERSHIP_LEDGER,
    EVIDENCE_TYPE_MERGER,
    EVIDENCE_TYPE_OPERATING_AGREEMENT,
    EVIDENCE_TYPE_OTHER,
    EVIDENCE_TYPE_PUBLICATION_SERVICE,
    EVIDENCE_TYPE_QUALIFICATION,
    EVIDENCE_TYPE_RE_DOMESTICATION,
    EVIDENCE_TYPE_REGULAR_COPY,
    EVIDENCE_TYPE_REGULAR_COPY_HISTORY,
    EVIDENCE_TYPE_REGISTERED_AGENT_SERVICE,
    EVIDENCE_TYPE_REGISTERED_AGENT_SERVICE_FILING,
    EVIDENCE_TYPE_REINSTATEMENT,
    EVIDENCE_TYPE_REINSTATEMENT_DOMESTIC,
    EVIDENCE_TYPE_S_CORP,
    EVIDENCE_TYPE_SERVICE_PROCESS_IMAGE,
    EVIDENCE_TYPE_SHARE_CERTIFICATE,
    EVIDENCE_TYPE_SS4,
    EVIDENCE_TYPE_STATE_COPY_FEE,
    EVIDENCE_TYPE_STOCK_LEDGER,
    EVIDENCE_TYPE_UCC_FILING,
    EVIDENCE_TYPE_UCC_SEARCH,
    EVIDENCE_TYPE_WITHDRAW,
    EVIDENCE_TYPE_WRITTEN_CONSENT_TO_ORGANIZE,
    EVIDENCE_TYPE_AGENT_RESIGNATION,
    EVIDENCE_TYPE_AMENDED_ANNUAL_REPORT,
    EVIDENCE_TYPE_ANNUAL_REPORT_EXTENSION,
    EVIDENCE_TYPE_AUDIT_RESULTS,
    EVIDENCE_TYPE_BRING_DOWN,
    EVIDENCE_TYPE_BUSINESS_LICENSE,
    EVIDENCE_TYPE_CERTIFICATE_OF_DESIGNATION,
    EVIDENCE_TYPE_CERTIFICATE_OF_FACT,
    EVIDENCE_TYPE_CERTIFICATE_OF_INCUMBENCY,
    EVIDENCE_TYPE_PRE_CLEARANCE_SUBMISSION,
    EVIDENCE_TYPE_CLIENT_SERVICE_AGREEMENT,
    EVIDENCE_TYPE_COMMERCIAL_REGISTERED_AGENT_REG,
    EVIDENCE_TYPE_COMMUNICATIONS_CONTACT_FORM,
    EVIDENCE_TYPE_WRITTEN_CONSENT,
    EVIDENCE_TYPE_CONTRACT_AGENT,
    EVIDENCE_TYPE_CORPORATE_DISCLOSURE,
    EVIDENCE_TYPE_CORRECTION,
    EVIDENCE_TYPE_DE_QUARTERLY_FRANCHISE_TAX_PAYMENT,
    EVIDENCE_TYPE_DESIGNATION,
    EVIDENCE_TYPE_DOI_FORM_12,
    EVIDENCE_TYPE_DOMESTICATION,
    EVIDENCE_TYPE_INITIAL_LIST,
    EVIDENCE_TYPE_LEI_CERTIFICATE,
    EVIDENCE_TYPE_LETTER_OF_CONSENT,
    EVIDENCE_TYPE_LICENSE,
    EVIDENCE_TYPE_LICENSE_RESEARCH_PACKET,
    EVIDENCE_TYPE_NAME_RESERVATION,
    EVIDENCE_TYPE_REVOCATION_OF_DISSOLUTION,
    EVIDENCE_TYPE_STATE_TAX_REGISTRATION,
    EVIDENCE_TYPE_STATEMENT_OF_AUTHORITY,
    EVIDENCE_TYPE_TITLE_SEARCH,
    EVIDENCE_TYPE_TRANSLATION,
    EVIDENCE_TYPE_UCC_COPIES,
]

FULFILLMENT_ACTION_REQUIRED_EVIDENCE_TYPES = [
        EVIDENCE_TYPE_WRITTEN_CONSENT_TO_ORGANIZE,
        EVIDENCE_TYPE_OPERATING_AGREEMENT,
        EVIDENCE_TYPE_MEMBERSHIP_LEDGER,
        EVIDENCE_TYPE_SHARE_CERTIFICATE,
        EVIDENCE_TYPE_BY_LAWS,
        EVIDENCE_TYPE_STOCK_LEDGER
]

DBA_PRODUCTS_ENABLE_FOR_PUBLICATION = [PRODUCT_NAME_DBA_REGISTRATION, PRODUCT_NAME_DBA_SEARCH]
ORDER_PRIORITY = [
    ('10', 'Urgent'),
    ('20', 'High'),
    ('30', 'Medium'),
    ('40', 'Low')
]
STATE_LINK_TYPE = [
    ('name-search', 'Name Search'),
    ('annual-reports', 'Annual Reports'),
    ('charitable-registration-search', 'Charitable Registration Search'),
    ('dpr', 'DPR'),
    ('forms', 'Forms'),
    ('state-bar', 'State Bar'),
    ('state-bar-voluntary', 'State Bar Voluntary'),
    ('state-fees', 'State Fees'),
    ('statuses', 'Statutes'),
    ('taxation', 'Taxation'),
    ('ucc-search', 'UCC Search')
]
THIRTEEN_MINUTES = 13 * 60

DEFAULT_BILLING_IN_ARREARS_FREQUENCY = 'monthly'
BILLING_IN_ARREARS_FREQUENCY_SELECTION = [(DEFAULT_BILLING_IN_ARREARS_FREQUENCY, DEFAULT_BILLING_IN_ARREARS_FREQUENCY.capitalize())]

WWI = "wwi"
CCP = "ccni_partnerships"
CC = "corp_creations"
SD = "sun_docs"
UAG = "uag"
OTHER = "other"