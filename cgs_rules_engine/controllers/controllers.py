from odoo import http
from odoo.http import request
import logging
from ..models.cgs_routing_constants import  SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

class RoutingTestAPI(http.Controller):

    @http.route('/routing/<routing_type>', type='json', auth='user', methods=['POST'], csrf=False)
    def rules_engine(self, routing_type, **post):

            if routing_type not in [SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE]:
                return self._error_response(10404, "Invalid Routing Type", f"The specified routing_type '{routing_type}' does not exist or is invalid.")

            request_data = request.jsonrequest

            account_id = request_data.get("account_id")
            case_type = request_data.get("case_type")
            document_type = request_data.get("document_type")
            jurisdiction = request_data.get("jurisdiction")
            entity_id = request_data.get("entity_id")

            if case_type and not isinstance(case_type, str):
                return self._error_response(10403, "Invalid Case Type Format", "The 'case_type' must be a string.")

            if jurisdiction and not isinstance(jurisdiction, str):
                return self._error_response(10403, "Invalid Jurisdiction Format","The 'jurisdiction' must be a string.")

            if document_type and not isinstance(document_type, list) :
                return self._error_response(10403, "Invalid Document Type Format", "The 'document_type' must be a list.")

            if not account_id:
                return self._error_response(10402, "Missing Required Fields", "The 'account_id' field is mandatory and cannot be empty.")

            if routing_type == GOV_DOCS_ROUTING_TYPE and case_type:
                return self._error_response(10401, "Unsupported Case Type", "The 'case_type' parameter is not allowed for routing_type 'GovDocs'.")

            if routing_type == GOV_DOCS_ROUTING_TYPE:
                if not any([document_type, jurisdiction, entity_id]):
                    return self._error_response(10402, "Missing Required Fields",
                                                "At least one of the following fields must be provided: 'document_type', 'jurisdiction', or 'entity'.")
            else:
                if not any([case_type, document_type, jurisdiction, entity_id]):
                    return self._error_response(10402, "Missing Required Fields",
                                                "At least one of the following fields must be provided: 'case_type', 'document_type', 'jurisdiction', or 'entity'.")

            if routing_type == GOV_DOCS_ROUTING_TYPE and document_type and len(document_type) > 1:
                return self._error_response(10403, "Invalid Document Type Format",
                                                "Govdocs cannot have multiple values for document_type.")

            if document_type is not None:
                document_type_ids = set()

                for doc_type in document_type:
                    # add matched document_type_ids into the list
                    document_type_ids |= set(
                        request.env['cgs.routing.test.rules'].check_document_type_exists(doc_type.strip(),routing_type))
                document_type = [(6, 0, list(document_type_ids))]
            else:
                document_type = [(6, 0, [])]

            if case_type:
                case_type_record = request.env['cgs.case.type'].search([('name', '=', case_type)], limit=1)
                if not case_type_record:
                    return self._error_response(
                        10402,
                        "Invalid Case Type",
                        f"The case type '{case_type}' is not valid or does not exist."
                    )
                case_type = case_type_record.id

            if jurisdiction:
                jurisdiction_record = request.env['res.country.state'].search([('name', '=', jurisdiction)], limit=1)
                if not jurisdiction_record:
                    return self._error_response(
                        10402,
                        "Invalid Jurisdiction",
                        f"The jurisdiction '{jurisdiction}' is not valid or does not exist."
                    )
                jurisdiction = jurisdiction_record.id

            if entity_id:
                entity_record = request.env['cgs.entity'].sudo().search([('id', '=', entity_id)], limit=1)
                if not entity_record:
                    return self._error_response(
                        10402,
                        "Invalid Entity",
                        f"The entity ID '{entity_id}' is not valid or does not exist."
                    )

            routing_test_rule = request.env['cgs.routing.test.rules'].sudo().with_context({
                'default_account_id': account_id,
                'default_routing_type': routing_type,
            }).create({
                'account_id': account_id,
                'jurisdiction_selection': jurisdiction,
                'document_type_selection': document_type,
                'case_type_selection': case_type,
                'entity_selection': entity_id,
            })

            try:

                result = routing_test_rule.action_run_test(is_api_call=True)

            except ValidationError as e:
                return self._error_response(10402, "Unknown error occurred", e.msg)
            if result.get('success'):
                return {
                    "email_to": result.get('to_emails'),
                    "email_cc": result.get('cc_emails'),
                    "mailing_address": result.get('mailing_address'),
                    "delivery_method": result.get('delivery_method', 'email'),
                    "matching_rule": result.get('matched_rule'),
                }
            else:
                if not result.get('mailing_address'):
                    return self._error_response(
                        10402,
                        "No matching rules found, Default routing will be applied",
                        "Default routing rule requires primary contact information. No Primary contact currently available for this account"
                    )
                return {
                    "email_to": result.get('to_emails'),
                    "email_cc": result.get('cc_emails'),
                    "mailing_address": result.get('mailing_address'),
                    "delivery_method": result.get('delivery_method', ''),
                    "matching_rule": "Default Routing",
                }


    def _error_response(self, error_code, error_detail, error_description):
        """Helper method to generate error responses in the required format."""
        return {
            "error_code": error_code,
            "error_detail": error_detail,
            "error_description": error_description,
        }