import psycopg2
import logging
from odoo import models, _
from odoo.exceptions import UserError
_logger = logging.getLogger(__name__)

DATA_FIELDS = (
    'ADDRESS_FOR_KEY_INDIVIDUALS',
    'COMMUNICATIONS_CONTACT_ADDRESS',
    'COMMUNICATIONS_CONTACT_EMAIL',
    'COMMUNICATIONS_CONTACT_NAME',
    'COMMUNICATIONS_CONTACT_PHONE',
    'CREATED_BY',
    'CREATED_DATE',
    'ENTITY_NAME',
    'JURISDICTION',
    'KEY_INDIVIDUALS',
    'LAST_MODIFIED_BY',
    'LAST_MODIFIED_DATE',
    'OFFICE',
    'REGISTRATION_TYPE',
    'STATE_FILE_NUMBER',
    'STATUS',
    'VERSION'
)


class RAEntityDataExport(models.Model):
    _inherit = 'cgs.entity'
    _name = 'cgs.ra.entity.data.export'

    def ra_entity_data_export(self, jurisdiction):
        dom_jur_id = self.env['res.country.state'].search([('name', '=', jurisdiction)], limit=1)
        if not dom_jur_id:
            # execution will be stopped and an error message will be displayed to the user in galaxy
            raise UserError(_("The jurisdiction %s provided is not valid.", jurisdiction))
        config = self.env['ir.config_parameter'].sudo()
        ra_host = config.get_param('cgs.ra_export_data_host')
        ra_user = config.get_param('cgs.ra_export_data_user')
        ra_pass = config.get_param('cgs.ra_export_data_pass')
        ra_db = config.get_param('cgs.ra_export_data_db')
        cnx = psycopg2.connect(dbname=ra_db, user=ra_user, password=ra_pass, host=ra_host, port='5432')
        sql_clear_table = "DELETE FROM WRA_RA_UNIT WHERE office NOT LIKE '%FM%'"
        cursor = cnx.cursor()
        cursor.execute(sql_clear_table)
        cnx.commit()

        units = self.env['cgs.entity.unit'].search([('jurisdiction_id', '=', dom_jur_id.id)])
        if len(units) > 0:
            rows = []
            for unit in units:
                contact = self.env['res.partner'].search([('parent_id', '=', unit.account_id.id), ('category_id.name', 'ilike', 'primary')], limit=1)
                if not contact:
                    contact = self.env['res.partner'].search([('parent_id', '=', unit.account_id.id)], limit=1)
                temp_row = []
                for field_name in DATA_FIELDS:
                    if field_name == 'ADDRESS_FOR_KEY_INDIVIDUALS' or field_name == 'COMMUNICATIONS_CONTACT_ADDRESS':
                        field_val = contact.contact_address or ""
                    elif field_name == 'COMMUNICATIONS_CONTACT_EMAIL':
                        field_val = contact.email or ""
                    elif field_name == 'COMMUNICATIONS_CONTACT_NAME':
                        field_val = contact.name or ""
                    elif field_name == 'COMMUNICATIONS_CONTACT_PHONE':
                        field_val = contact.phone or ""
                    elif field_name == 'CREATED_BY':
                        field_val = "galaxy-cron"
                    elif field_name == 'CREATED_DATE':
                        field_val = unit.entity_id.create_date
                    elif field_name == 'ENTITY_NAME':
                        field_val = unit.entity_id.name
                    elif field_name == 'JURISDICTION':
                        field_val = jurisdiction
                    elif field_name == 'KEY_INDIVIDUALS':
                        field_val = contact.name or ""
                    elif field_name == 'LAST_MODIFIED_BY':
                        field_val = "galaxy-cron"
                    elif field_name == 'LAST_MODIFIED_DATE':
                        field_val = unit.entity_id.write_date
                    elif field_name == 'OFFICE':
                        field_val = unit.company_id.display_name or ""
                    elif field_name == 'REGISTRATION_TYPE':
                        field_val = unit['filing_type'].capitalize() or ""
                    elif field_name == 'STATE_FILE_NUMBER':
                        field_val = unit['state_file_number'] or None
                    elif field_name == 'STATUS':
                        field_val = unit['status'] or ""
                    elif field_name == 'VERSION':
                        field_val = 1
                    temp_row.append(field_val)
                rows.append(tuple(temp_row))
            sql_query = """INSERT INTO WRA_RA_UNIT (
                ADDRESS_FOR_KEY_INDIVIDUALS,
                COMMUNICATIONS_CONTACT_ADDRESS,
                COMMUNICATIONS_CONTACT_EMAIL,
                COMMUNICATIONS_CONTACT_NAME,
                COMMUNICATIONS_CONTACT_PHONE,
                CREATED_BY,
                CREATED_DATE,
                ENTITY_NAME,
                JURISDICTION,
                KEY_INDIVIDUALS,
                LAST_MODIFIED_BY,
                LAST_MODIFIED_DATE,
                OFFICE,
                REGISTRATION_TYPE,
                STATE_FILE_NUMBER,
                STATUS,
                VERSION
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""
            try:
                cursor.executemany(sql_query, rows)
                cnx.commit()
                _logger.info("Successfully exported %s records to WRA_RA_UNIT" % len(rows))
            except psycopg2.Error as err:
                _logger.exception(err)
                cnx.close()
            finally:
                cnx.close()
        else:
            # execution will be stopped and an error message will be displayed to the user in galaxy
            raise UserError(_("There are no 'active' entities for %s.", jurisdiction))
