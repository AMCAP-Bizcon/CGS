# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError

import logging
import paramiko

_logger = logging.getLogger(__name__)


class SftpConnection(models.Model):
    _name = 'sftp.connection'
    _description = "SFTP Connection"

    name = fields.Char('Server Name', copy=False)
    sftp_host = fields.Char('Host')
    user_name = fields.Char('User Name')
    password = fields.Char('Password')
    port = fields.Integer('Port', default=22)
    folder_path = fields.Char('Absolute or relative path of working directory')
    history_ids = fields.One2many('sftp.history', 'connection_id', string='History')

    _sql_constraints = [
        ('name_uniq', 'unique (name)', 'The name of sftp server must be unique!')
    ]

    def connection(self, sftp_host, user_name, password, port):
        try:

            transport = paramiko.Transport((sftp_host, port))
            transport.connect(username=user_name, password=password)

            sftp = paramiko.SFTPClient.from_transport(transport)
            return transport, sftp
        except Exception as e:
            raise UserError(_("Make Sure SFTP Configuration Details are Valid.", e))

    def sftp_send(self, file_path, remote_filename=None):
        transport = sftp = None
        if remote_filename:
            filename = remote_filename
        else:
            filename = file_path.split('/').pop()

        try:
            transport, sftp = self.connection(self.sftp_host, self.user_name, self.password, self.port)
            if self.folder_path:
                sftp.chdir(self.folder_path)
            sftp.put(file_path, remote_filename)
            check_files = sftp.listdir()

            if filename in check_files:
                self.env['sftp.history'].create({
                    'name': filename,
                    'sftp_host': self.sftp_host,
                    'date': fields.Date.today(),
                    'status': 'Success',
                    'connection_id': self.id
                })
                _logger.info('\n\n* Success * \n%s File Successfully Generated and Transferred to %s This Location.\n',
                             filename, self.folder_path or '')
            else:
                self.env['sftp.history'].create({
                    'name': filename or '',
                    'sftp_host': self.sftp_host,
                    'date': fields.Date.today(),
                    'status': 'Fail',
                    'connection_id': self.id
                })
                _logger.error('\n\n* Failed * \nFile not Generated !\n')
        except Exception as e:
            self.env['sftp.history'].create({
                'name': filename or '',
                'sftp_host': self.sftp_host,
                'date': fields.Date.today(),
                'status': 'Fail (Please check the Configuration, Given Details are not correct!)',
                'connection_id': self.id
            })
            _logger.error('\n\n* Failed * \nGiven Configuration Details are wrong.\n', e)
        finally:
            sftp.close()
            transport.close()


class SftpHistory(models.Model):
    _name = 'sftp.history'
    _description = "SFTP History"

    name = fields.Char('File Name')
    sftp_host = fields.Char('Host')
    date = fields.Date('Last Export Date')
    status = fields.Char('Status')
    connection_id = fields.Many2one('sftp.connection')
