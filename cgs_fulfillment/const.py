SELECTION_NO_EVIDENCE = [('not_provided_jurisdiction', 'Evidence not provided by jurisdiction.'), ('', 'Evidence attached to related service line')]
EVIDENCE_PATH_S3 = 'manual'
SIGNED_URL_EXPIRY_IN_MS = 604800
EMPTY_EIN = "EIN has no value"
INVALID_EIN = "EIN must be a nine digit number in the following format: XX-XXXXXXX"
CARRIERS = [
    ('fedex', 'FedEx'),
    ('ups', 'UPS'),
    ('dhl', 'DHL')
]
METHOD_OF_FILING = [
    ('online', 'Online'),
    ('paper_online', 'Paper - Online'),
    ('paper_physical', 'Paper - Physical'),
    ('vendor', 'Vendor'),
    ('carrier', 'Carrier')
]

DBA_FILING_TYPE = [
    ('', ''),
    ('CITY_ONLY', 'City Only'),
    ('COUNTY_AND_STATE', 'County and State'),
    ('COUNTY_ONLY', 'County Only'),
    ('NO_LAW', 'No Law'),
    ('STATE_ONLY', 'State Only'),
    ('STATE_OR_COUNTY', 'State or County'),
]

DBA_TERM = [
    ('ALTERNATE_NAME', 'Alternate Name'),
    ('ASSUMED_BUSINESS_NAME', 'Assumed Business Name'),
    ('ASSUMED_NAME', 'Assumed Name'),
    ('ASSUMED_OR_FICTITIOUS_NAME', 'Assumed or Fictitious Name'),
    ('BUSINESS_NAME', 'Business Name'),
    ('BUSINESS_NAME/DBA', 'Business Name/DBA'),
    ('FICTITIOUS_BUSINESS_NAME', 'Fictitious Business Name'),
    ('FICTITIOUS_FIRM_NAME', 'Fictitious Firm Name'),
    ('FICTITIOUS_NAME', 'Fictitious Name'),
    ('NO_LAW_-_SERVICE/TRADEMARK', 'No Law - Service/Trademark '),
    ('TRADE,_BUSINESS_&_FICTITIOUS_NAME', 'Trade, Business & Fictitious Name'),
    ('TRADE_NAME', 'Trade Name'),
    ('TRADE_NAME/FRANCHISE_NAME', 'Trade Name/Franchise Name'),
    ('TRADEMARK', 'Trademark'),
]

DBA_SIGNATURE_REQUIREMENT = [
    ('AGENT', 'Agent'),
    ('ATTORNEY_IN_FACT', 'Attorney in Fact'),
    ('AUTHORIZED_PERSON', 'Authorized Person'),
    ('CONFORMED_SIGNATURE_FOR_LISTED_OFFICER', 'Conformed Signature for Listed Officer'),
    ('LISTED_OFFICER', 'Listed Officer'),
    ('SPECIAL_SECRETARY/MANAGER', 'Special Secretary/Manager'),
    ('N/A', 'N/A'),
]

DBA_ADDRESS_REQUIREMENT = [
    ('BUSINESS_LOCATION_IN_COUNTY', 'Business Location in County'),
    ('N/A', 'N/A'),
    ('NO', 'No'),
]

DBA_NAME_AVAILABILITY = [
    ('N/A', 'N/A'),
    ('NO', 'No'),
    ('VARIES', 'Varies'),
    ('YES', 'Yes'),
]
