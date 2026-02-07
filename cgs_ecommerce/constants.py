import typing

from pydantic import BaseModel, EmailStr
from typing import Optional


CGS_CONTACT_TYPE = 'contact'
CGS_ACCOUNT_TYPE = 'account'
CGS_ADDRESS_TYPE = 'address'
SMALL_ACCOUNT_SIZE = 'entrepreneur'
PRODUCT_VARIANT_NOT_FOUND_ERROR_MSG = 'No product variant found for the specified criteria.'
PRODUCT_TEMPLATE_NOT_FOUND_ERROR_MSG = 'No product template found for the specified criteria:'
COMPANY_NOT_FOUND_ERROR_MSG = 'No company found with that name.'
ORDER_NOT_FOUND_ERROR_MSG = 'No order found for that id.'
PRICELIST_NOT_FOUND_ERROR_MSG = 'No pricelist found with that name.'
ROUTINE_FILING_SPEED = 'Routine'
PRIMARY_RES_PARTNER_CATEGORY = 'Primary'
BILLING_RES_PARTNER_CATEGORY = 'Billing'
ECOMM_PAYMENT_DESCRIPTION = 'Payment created by ecomm integration.'
DIRECTOR_GOVERNANCE_TYPE = 'director'
MANAGER_GOVERNANCE_TYPE = 'manager'
MEMBER_GOVERNANCE_TYPE = 'member'
OFFICER_GOVERNANCE_TYPE = 'officer'
PRESIDENT_TITLE = 'President'
VICE_PRESIDENT_TITLE = 'Vice President'
TREASURER_TITLE = 'Treasurer'
SECRETARY_TITLE = 'Secretary'
DEFAULT_PAYMENT_PROVIDER_NAME = 'stripe'
DEFAULT_OWNERSHIP_CLASS_NAME = 'Common'

class CreateAccountRequest(BaseModel):
    email: str
    size: Optional[str] = SMALL_ACCOUNT_SIZE

class CreateAccountPaymentMethodRequest(BaseModel):
    paymentIntentId: str

class Contact(BaseModel):
    firstName: Optional[str] = None
    lastName: Optional[str] = None
    title: Optional[str] = None
    companyName: Optional[str] = None
    addressLine1: Optional[str] = None
    addressLine2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    stateCode: Optional[str] = None
    zip: Optional[str] = None
    country: Optional[str] = None
    countryCode: Optional[str] = None
    email: Optional[str] = None # Should be EmailStr, but I can't figure out the error right now
    phone: Optional[str] = None
    ownershipPercent: Optional[str] = None
    isCompany: Optional[bool] = None

class ProductData(BaseModel):
    name: str
    product_template_external_id: str
    productAttributes: dict
    total_price: int
    state_cost: int
    service_fee: int
    quantity: int

class CreateOrderRequest(BaseModel):
    accountContact: Contact
    invoiceContact: Contact
    deliveryContact: Optional[Contact] = None
    entityName: str
    altEntityName: Optional[str] = None
    entityType: str
    businessName: str
    pricelistName: str
    products: typing.List[ProductData]
    paymentId: str
    notes: typing.List[str]
    externalOrderId: str
    stateFileNumber: Optional[str] = None
    entityJurisdiction: str
    accountManagerEmail: str

class FinalizeOrderRequest(BaseModel):
    entityAddress: Optional[Contact] = None
    ein: Optional[str] = None
    principalActivity: Optional[str]
    directors: typing.List[Contact]
    owners: typing.List[Contact]
    members: typing.List[Contact]
    managers: typing.List[Contact]
    president: Optional[Contact]
    vicePresident: Optional[Contact]
    treasurer: Optional[Contact]
    secretary: Optional[Contact]
    altRegisteredAgentAddress: Optional[Contact] = None
    governmentDocumentContact: Optional[Contact] = None
    serviceOfProcessContact: Optional[Contact] = None
    numTotalShares: Optional[int] = None
    parValue: Optional[float] = None
    numIssuedShares: Optional[int] = None
    ss4ResponsiblePartyContact: Optional[Contact]
    numberOfEmployees: Optional[int] = None
    ssn: Optional[str] = None
    initialCapitalContribution: Optional[str] = None
    stateFileNumber: Optional[str] = None
    managementStructure: Optional[str] = None