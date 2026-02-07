# -*- coding: utf-8 -*-
from odoo import api, fields, models, _

import tempfile
import csv
import os

class ResPartner(models.Model):
    _inherit = 'res.partner'

    def _ofac_report_csv_file_move_to_sftp(self, connection_name):
        header = ['ID', 'Name', 'Account', 'Account/Street', 'Account/Street2', 'Account/City',
            'Account/State', 'Account/Zip', 'Account/Country', 'Email', 'Phone', 'Active']
        now = fields.Date.today().strftime("%m.%d.%Y")
        prefix = 'Client_OFAC_Scanning_File_' + now
        suffix = '.csv'
        remote_filename = prefix + suffix
        file_fd, file_path = tempfile.mkstemp(suffix=suffix, prefix=prefix)
        with open(file_path, 'w') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=header)
            writer.writeheader()
            for partner in self.env['res.partner'].search([('cgs_type', '=', 'contact')]):
                account = partner.parent_id
                writer.writerow({
                    'ID': partner.id,
                    'Name': partner.name,
                    'Account': account.name or '',
                    'Account/Street': account.street or '',
                    'Account/Street2': account.street2 or '',
                    'Account/City': account.city or '',
                    'Account/State': account.state_id.name or '',
                    'Account/Zip': account.zip or '',
                    'Account/Country': account.country_id.name or '',
                    'Email': partner.email or '',
                    'Phone': partner.phone or '',
                    'Active': partner.active,
                })
        csvfile.close()
        connection = self.env['sftp.connection'].search([('name','=', connection_name)], limit=1)
        if not connection:
            raise UserError(_("Given %s SFTP server not found, Make Sure SFTP Server name is correct.",connection_name))
        connection.sftp_send(file_path, remote_filename)
        os.remove(file_path)
