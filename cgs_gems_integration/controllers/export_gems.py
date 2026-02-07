from odoo import http
from odoo.http import request, content_disposition
import io
import xlsxwriter
from odoo.addons.cgs_gems_integration.const import ENTITY_API_STATUS_SENT_TO_GEMS_MANUALLY

class ExportGEMSController(http.Controller):

    @http.route('/export/entity/changes/gems', type='http', auth='user')
    def export_entity_changes(self, **kwargs):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet("Entity Changes")

        bold_format = workbook.add_format({'bold': True})

        headers = ['Galaxy Entity ID', 'Entity name', 'GEMS Entity ID', 'Account', 'GEMS Account ID', 'Entity type', 'Domestic Jurisdiction',
                   'Fiscal year end', 'Date of formation', 'Jurisdiction (unit level)', 'Forced name (unit level)', 'Filing type (unit level)', 'Status (unit level)', 'State file number (unit level)', 'Registration date (unit level)', 'Effective date (unit level)', 'Next filing date (unit level)', 'Termination date (unit level)', 'Filing name and address (CCNI/UAG) (unit level)', 'AR Managed (yes/no) (unit level)' ]
        for col_num, header in enumerate(headers):
            worksheet.write(0, col_num, header, bold_format)

        entities = request.env['cgs.entity'].search([('gems_entity_api_status','=',ENTITY_API_STATUS_SENT_TO_GEMS_MANUALLY[0])], limit=500)

        for row_num, entity in enumerate(entities, start=1):
            domestic_unit = entity._get_domestic_unit()
            ra_name = ""
            ra_address = ""
            if domestic_unit:
                ra_name = domestic_unit.get_agent_name()
                ra = domestic_unit.ra_id
                if ra:
                    ra_address = ra._get_name()

            col_values = [
                entity.id,
                entity.name,
                entity.gems_entity_id,
                entity.account_id.name,
                entity.account_id.gems_account_id,
                entity.entity_type,
                entity.domestic_jurisdiction_id.name,
                entity.fiscal_month_day,
                entity.date_of_formation,
                domestic_unit.jurisdiction_name if domestic_unit else None,
                domestic_unit.forced_name if domestic_unit else None,
                domestic_unit.filing_type if domestic_unit else None,
                domestic_unit.status if domestic_unit else None,
                domestic_unit.state_file_number if domestic_unit else None,
                domestic_unit.registration_date if domestic_unit else None,
                domestic_unit.effective_date if domestic_unit else None,
                domestic_unit.next_filing_date if domestic_unit else None,
                domestic_unit.termination_date if domestic_unit else None,
                ra_name +"  "+ ra_address,
                domestic_unit.ar_applicable if domestic_unit else None
            ]
            for col_index, col_value in enumerate(col_values):
                worksheet.write(row_num, col_index, str(col_value or ''))
        workbook.close()
        output.seek(0)

        return request.make_response(
            output.read(),
            headers=[
                ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
                ('Content-Disposition', content_disposition('entity_changes_gems.xlsx'))
            ]
        )