import base64
import io

from PyPDF2.errors import PdfReadError

from odoo import models, fields
from odoo.exceptions import ValidationError
from odoo.tools.pdf import PdfFileWriter, PdfFileReader
from datetime import datetime
from odoo.addons.cgs.const import UCC_FILING_PRODUCTS, PRODUCT_NAME_UCC_SEARCH_RESULTS_REPORT, MERGE_EVIDENCE_EVENT, UCC_SEARCH_RESULTS_REPORT_PRODUCT, UCC_ADDONS
import re
from odoo.addons.cgs_order_wizard.const import UCC_COPY


class CgsFulfillmentUcc(models.Model):

    _inherit = ['cgs.fulfillment.base', 'mail.activity.mixin', 'mail.thread']
    _name = 'cgs.fulfillment.ucc'
    _description = 'UCC specific fulfillment model'

    price_unit = fields.Float(related='order_line_id.price_unit', string='Unit Price')
    product_template_id = fields.Many2one(related='parent_id.product_template_id')
    search_term = fields.Char(related='parent_id.ucc_regarding_description', readonly=False)
    search_reference = fields.Char(related='parent_id.ucc_regarding_reference', readonly=False)
    search_result = fields.Char(related='parent_id.ucc_regarding_result', readonly=False)
    from_date = fields.Date(related='parent_id.ucc_regarding_from_date', readonly=False)
    through_date = fields.Date(related='parent_id.ucc_regarding_through_date', readonly=False)
    ucc_filing_type = fields.Selection(related='order_line_id.search_term_id.search_term_info_id.ucc_filing_type', string='Filing Type', readonly=False)
    copies = fields.Selection(related='parent_id.copies', readonly=False)
    no_show_copies = fields.Boolean(compute='_compute_show_copies')
    is_ucc_copy = fields.Boolean(compute='_compute_is_ucc_copy')
    is_file_ucc = fields.Boolean(compute='_compute_is_file_ucc')
    timeframe = fields.Selection(related='order_line_id.search_term_id.search_term_info_id.timeframe', readonly=False)
    ucc_filing_date = fields.Date(related='order_line_id.search_term_id.search_term_info_id.ucc_filing_date', readonly=False)
    ucc_filing_number = fields.Char(related='order_line_id.search_term_id.search_term_info_id.ucc_filing_number', readonly=False)
    is_search_term_required = fields.Boolean(compute='_compute_is_search_term_required')


    def _compute_is_file_ucc(self):
        self.is_file_ucc = False
        if self.product_template_id.name in UCC_FILING_PRODUCTS:
            self.is_file_ucc = True

    def _compute_is_ucc_copy(self):
        for record in self:
            record.is_ucc_copy = False
            if record.product_template_id.name == UCC_COPY:
                record.is_ucc_copy = True

    def _compute_is_search_term_required(self):
        if self.product_template_id.name == UCC_SEARCH_RESULTS_REPORT_PRODUCT:
            self.is_search_term_required = False
        else:
            self.is_search_term_required = True

    def _compute_show_copies(self):
        for record in self:
            if record.product_template_id.name in UCC_ADDONS:
                record.no_show_copies = True
            else:
                record.no_show_copies = False

    def date_validator(self, from_date, through_date):
        if from_date and through_date:
            from_date = datetime.strptime(from_date, "%Y-%m-%d")
            through_date = datetime.strptime(through_date, "%Y-%m-%d")
            if from_date >= through_date:
                raise ValidationError('Through Date should be greater than From Date.')

    def write(self, vals):
        res = super(CgsFulfillmentUcc, self).write(vals)
        if 'from_date' in vals and 'through_date' in vals:
            self.date_validator(from_date=vals['from_date'], through_date=vals['through_date'])
        elif 'from_date' in vals and self.through_date:
            self.date_validator(from_date=vals['from_date'], through_date=str(self.through_date))
        elif self.from_date and 'through_date' in vals:
            self.date_validator(from_date=str(self.from_date), through_date=vals['through_date'])
        return res

    def get_filing_type_selection_label(self):
        ucc_filing_type_label = ""
        ucc_filing_type_selections = self.fields_get(allfields=['ucc_filing_type'])['ucc_filing_type']['selection']
        for key, label in ucc_filing_type_selections:
            if key == self.ucc_filing_type:
                ucc_filing_type_label = label
                break
        return ucc_filing_type_label


    def _create_quantity_service_mapping(self):
        quantity_service_mapping = {}
        for ucc_fulfillment in self:
            product = ucc_fulfillment.product_template_id.name
            if ucc_fulfillment.search_term or ucc_fulfillment.search_reference\
                    or ucc_fulfillment.through_date or ucc_fulfillment.from_date or ucc_fulfillment.timeframe:
                if ucc_fulfillment.product_template_id.name in quantity_service_mapping:
                    quantity_service_mapping[product]+=1
                else:
                    quantity_service_mapping[product] = 1
        return quantity_service_mapping


    def search_term_mapping(self):
        search_term_mapping = {}
        for ucc_fulfillment in self:
            combination_found = False
            search_term = ucc_fulfillment.search_term
            jurisdiction = ucc_fulfillment.jurisdiction_ptav_id.name
            sub_jurisdiction = ucc_fulfillment.order_line_id.sub_jurisdiction_id.name
            search_reference = ucc_fulfillment.search_reference
            timeframe = ucc_fulfillment.timeframe
            from_date = ucc_fulfillment.from_date
            through_date = ucc_fulfillment.through_date
            search_term_regarding_info = [search_reference,timeframe,from_date,through_date, search_term]
            product = ucc_fulfillment.product_template_id.name.upper()
            if product in search_term_mapping:
                for items in search_term_mapping[product]:
                    if items[0] == jurisdiction and items[1] == sub_jurisdiction:
                        items[2].append(search_term_regarding_info)
                        combination_found = True
                        break
                if not combination_found:
                    search_term_mapping[product].append([jurisdiction, sub_jurisdiction, [search_term_regarding_info]])
            else:
                search_term_mapping[product] = [[jurisdiction, sub_jurisdiction, [search_term_regarding_info]]]
        return search_term_mapping

    # Taking reference from other fulfillment units will change payload as per ucc items for autograf
    # Will add search term related data in this method when autograf is enabled for UCC products
    def _get_order_data(self, fulfillment, request_data):
        request_data['details'] = fulfillment._get_order_line_data()
        request_data['ancillaryJurisdictionData'] = []
        entity_unit_id = self.parent_id.entity_id._get_domestic_unit()
        # Populate entity data
        request_data['entity'] = fulfillment.entity_id._get_entity_json(request_data, entity_unit_id)
        return request_data

    def get_ucc_search_result_report_line(self):
        create_search_result_report_fulfillment = True
        order_line = None
        for line in self.order_id.order_line:
            if line.fulfillment_workflow_id:
                if line.product_template_id.name == PRODUCT_NAME_UCC_SEARCH_RESULTS_REPORT:
                    order_line = line
                    create_search_result_report_fulfillment = False
                    break

        if create_search_result_report_fulfillment:
            order_line = self.order_id._create_order_line(PRODUCT_NAME_UCC_SEARCH_RESULTS_REPORT)
        return order_line

    #TODO: Remove, this method is deprecated.
    def _get_merged_evidence(self, records, request_data, file_name):
        order_line = self.get_ucc_search_result_report_line()

        if order_line:
            evidence_path = [file_name]
            for record in records:
                parent = record._get_parent(record.id)
                detail = parent._get_order_line_data()
                evidence_path.extend(detail['evidencePath'])
            request_data['details'] = order_line.fulfillment_workflow_id._get_order_line_data()
            request_data['details']['evidence_path'] = evidence_path
            request_data['eventType'] = MERGE_EVIDENCE_EVENT
            self.order_id._send_to_event_bridge(request_data)

    def build_ucc_search_result_report(self, new_name='UCC_search_results.pdf'):
        report = self.env.ref('cgs_fulfillment.cgs_report_ucc_fulfillment')
        res = report._render_qweb_pdf(self.ids)[0]
        attachments = self.get_evidence_attachments()
        skipped_files = []
        if attachments:
            writer = PdfFileWriter()
            write_pdf(writer, res)
            for attachment in attachments:
                if not write_pdf(writer, base64.b64decode(attachment.datas), raise_if_fail=False):
                    skipped_files.append(attachment.display_name)
            with io.BytesIO() as _buffer:
                writer.write(_buffer)
                res = _buffer.getvalue()
        ucc = self.get_ucc_search_result_report_line().fulfillment_workflow_id._get_subtask()
        ucc.status = 'ready_for_delivery'
        # XXX: We get a new evidence with the PDF attached by creating a new attachment
        # for the search result fulfillment line. This is accomplished by the customization
        # on the res.attachment creation method. custom-addons/cgs_fulfillment/models/ir_attachment.py
        self.env['ir.attachment'].create({
            'name': new_name,
            'description': new_name,
            'datas': base64.b64encode(res),
            'mimetype': 'application/pdf',
            'res_model': ucc._name,
            'res_id': ucc.id
        })
        res = ucc.get_access_action()
        if skipped_files:
            message = f"""The UCC Search Result Report was generated, but some files could not be included.
            <br/>
            Please review them manually:
            <br/>
            <ul>
            {''.join(f'<li>{x}</li>' for x in skipped_files)}
            </ul>
            """
            ucc.message_post(body=message)
            res["context"] = {'show_ucc_report_failed_files_warning': ucc.id}
        return res

    def get_evidence_attachments(self):
        """Return the first attachment from each evidence.
        Evidences should have only one attachment"""
        attachments = self.env["ir.attachment"]
        for evidence in self.evidence_ids:
            # Assuming 'evidences' contains ir.attachment records with PDFs
            attachments+=evidence.attachment_ids[:1]
        return attachments

    def _get_parent(self, subtask_id):
        return self.env['cgs.fulfillment.workflow'].search([
            ('subtask_id', '=', subtask_id),
            ('subtask_model', '=', 'cgs.fulfillment.ucc')
        ])

    def _get_valid_order_notes(self, order_message_id):
        match = re.search('<p>Search Notes:(.*?)', order_message_id.body)
        return True if match else False


# TODO: Move these 2 function to a high level module to make them accessible to be reused.
def write_pdf(writer, pdf_content, raise_if_fail=True):
    """Read the PDF and add page by page to the writer."""
    try:
        reader = PdfFileReader(io.BytesIO(pdf_content), strict=False)
    except PdfReadError:
        try:
            # Try merging resetting EOF.
            reader = PdfFileReader(
                io.BytesIO(reset_eof(pdf_content)), strict=False
            )
        except PdfReadError:
            if raise_if_fail:
                raise
            return False
    for page in range(0, reader.getNumPages()):
        writer.addPage(reader.getPage(page))
    return True


def reset_eof(pdf_file):
    """Reset PDF content to prevent error

    PyPDF2.utils.PdfReadError: EOF marker not found

    https://stackoverflow.com/questions/45390608/eof-marker-not-found-while-use-pypdf2-merge-pdf-file-in-python

    """
    txt = io.BytesIO(pdf_file).readlines()
    actual_line = len(txt)-1
    for i, x in enumerate(txt[::-1]):
        if b'%%EOF' in x:
            actual_line = len(txt)-i-1
            break
    txtx = txt[:actual_line] + [b'%%EOF']
    with io.BytesIO() as _buffer:
        _buffer.writelines(txtx)
        return _buffer.getvalue()
