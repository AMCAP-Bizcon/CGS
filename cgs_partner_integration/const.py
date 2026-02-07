CONTACT_TYPE_ACCOUNT = 'ACCOUNT'
CONTACT_TYPE_SHIPPING = 'SHIPPING'
CONTACT_TYPE_MAILING = 'MAILING'
CONTACT_TYPE_PRIMARY = 'PRIMARY'
CONTACT_TYPE_TAX = 'TAX'
CONTACT_TYPE_OWNERSHIP='OWNERSHIP'
FILING_TYPE = {'DOMESTIC': 'domestic', 'FOREIGN': 'foreign'}
PERSON = 'PERSON'
SIZE = 'entrepreneur'
COMPANY = 'COMPANY'
COMPLETE = 'complete'
CANCELLED = 'cancelled'
READY = 'ready'
READY_FOR_DELIVERY = 'ready_for_delivery'
TRY_LATER = 'try_later'
ACTION_REQUIRED = 'action_required'
AUTOMATION_READY = 'waiting_for_automation'
CONTACT_TYPE_PRINCIPAL = "PRINCIPAL"
MANUAL = 'none'
ERROR = 'error'
WAITING_FOR_STATE = 'waiting_for_state'
IN_PROGRESS = 'in_progress'
WAITING_FOR_CLIENT = 'waiting_for_client'
SSN = 'ssn'
SOURCE = 'Galaxy'
DETAIL_TYPE = 'Galaxy-fulfillment-process'
ANCILLARY_JURISDICTION_DATA = 'ancillaryJurisdictionData'
COUNTY = 'county'
FISCAL_YEAR = '12/31'
TAX_CONTACT = 'taxContact'
EIN_RES_PARTNER_CATEGORY = 'EIN'
TAX = 'Tax'
LLC = 'LLC'
MANAGEMENT_STRUCTURE = {'member': 'MEMBER', 'manager': 'MANAGER', 'director': 'DIRECTOR',
                        'officer': 'OFFICER', 'managing_member': 'MANAGING_MEMBER'}

STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
          "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
          "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
          "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
          "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
          "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
          "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
          "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
          "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin",
          "WY": "Wyoming", "DC": "District of Columbia"}

PRODUCT_TYPES = {
    'FORMATION': 'Formation',
    'RA': 'Registered Agent Service',
    'AR': 'Annual Report Filing Service - Opt In',
    'EIN': 'EIN',
    'SCORP': 'S Corp',
    'DBA': 'DBA Registration',
    'SEAL': 'Seal',
    'KIT': 'Kit Domestic',
    'OA': 'Operating Agreement',
    'INITIALREPORT': 'Initial Report Service',
    'COA': 'Change of Registered Agent',
    'AR_OneTimeFiling': 'Annual Report Filing - One Time',
    'AARS_Subscription': 'Annual Report Filing Service - Opt In',
    'RA_Standalone': 'Registered Agent Service',
    'Written_Consent_Letter': 'Written Consent Letter',
    'COGS': 'Good Standing Certificate',
    'QUALIFICATION': 'Qualification'
}

GALAXY_PARTNER_PRODUCT_MAPPING = {
    'Formation': 'FORMATION',
    'Registered Agent Service': 'RA',
    'Annual Report Filing Service - Opt In': 'AR',
    'EIN': 'EIN',
    'S Corp': 'SCORP',
    'DBA Registration': 'DBA',
    'Seal': 'SEAL',
    'Kit Domestic': 'KIT'
}

SERVICE_LEVELS = {
    'ROUTINE': 'Routine',
    'EXPEDITE': 'Expedited',
    '24 Hour': '24 Hour'
}

ENTITY_TYPE = {
    'CORP': 'Corp',
    'LLC': 'LLC',
    'GP': 'GP',
    'NP': 'Nonprofit',
    'LP': 'LP',
    'LLP': 'LLP',
    'LLLP': 'LLLP',
    'LLC-series': 'LLC- Series',
    'NS-corporation': 'Nonstock'
}

AUTOGRAF_CONST = {
    'sourceSystem': 'GALAXY',
    'workflowType': 'RPA',
    'registeredAgent': 'TB',
    'contact_type': {
        'PRIMARY': 'SUBMITTER',
        'ACCOUNT': 'ORDERED_FOR',
        'SHIPPING': 'MAILING'
    },
    'service_levels': {
        'ROUTINE': 'STANDARD',
        'EXPEDITE': 'EXPEDITE',
    },
    'county': 'Alachua County',
    'states': {"AL": "ALABAMA", "AK": "ALASKA", "AZ": "ARIZONA", "AR": "ARKANSAS", "CA": "CALIFORNIA", "CO": "COLORADO",
               "CT": "CONNECTICUT", "DE": "DELAWARE", "FL": "FLORIDA", "GA": "GEORGIA", "HI": "HAWAII", "ID": "IDAHO",
               "IL": "ILLINOIS", "IN": "INDIANA", "IA": "IOWA", "KS": "KANSAS", "KY": "KENTUCKY", "LA": "LOUISIANA",
               "ME": "MAINE", "MD": "MARYLAND", "MA": "MASSACHUSETTS", "MI": "MICHIGAN", "MN": "MINNESOTA",
               "MS": "MISSISSIPPI", "MO": "MISSOURI", "MT": "MONTANA", "NE": "NEBRASKA", "NV": "NEVADA",
               "NH": "NEW_HAMPSHIRE", "NJ": "NEW_JERSEY", "NM": "NEW_MEXICO", "NY": "NEW_YORK", "NC": "NORTH_CAROLINA",
               "ND": "NORTH_DAKOTA", "OH": "OHIO", "OK": "OKLAHOMA", "OR": "OREGON", "PA": "PENNSYLVANIA",
               "RI": "RHODE_ISLAND", "SC": "SOUTH_CAROLINA", "SD": "SOUTH_DAKOTA", "TN": "TENNESSEE", "TX": "TEXAS",
               "UT": "UTAH", "VT": "VERMONT", "VA": "VIRGINIA", "WA": "WASHINGTON", "WV": "WEST_VIRGINIA",
               "WI": "WISCONSIN",
               "WY": "WYOMING",  "DC": "District of Columbia"}
}

ADD_ON_EIN = 'cgs.product_template_ein'
ADD_ON_DBA = 'cgs.product_template_dba_registration'
ADD_ON_SCORP = 'cgs.product_template_s_corp'
ADD_ON_KIT = 'cgs.product_template_kit_domestic'
ADD_ON_OA = 'cgs.product_template_operating_agreement'
ADD_ON_IR = 'cgs.product_template_initial_report_service'
ADD_ON_COGS = 'cgs.product_template_good_standing_certificate'

IRS_STATES = ["Nevada"]
IRSF_STATES = ["Alaska", "California", "Washington"]

LIABILITY_SELECTION = {
    'shall not be liable for the debts': 'not_liable_for_debts',
    'shall be liable for all debts': 'liable_for_all_debts',
    'shall be liable for specific debts': 'liable_for_specific_debts',
}

RESEARCH = 'research'


