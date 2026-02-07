# -*- coding: utf-8 -*-
import tempfile
import os

from odoo import api, fields, models, _


class AccountMove(models.Model):
	_inherit = "account.move"

	def cash_receipt_header_file_move_to_sftp(self, connection_name):
		now = fields.Datetime.now().strftime("%Y-%m-%d")
		file_fd, file_path = tempfile.mkstemp(suffix='.txt', prefix='Cash_Receipts_Header_'+now)

		if self.env.user.company_id.fiscalyear_lock_date:
			self.env['cash.receipt'].with_context(lock_date=self.env.user.company_id.fiscalyear_lock_date,file_path=file_path).download_header_file()
		else:
			self.env['cash.receipt'].with_context(file_path=file_path).download_header_file()

		connection = self.env['sftp.connection'].search([('name','=', connection_name)], limit=1)
		connection.sftp_send(file_path)
		os.remove(file_path)

	def cash_receipt_detail_file_move_to_sftp(self, connection_name):
		now = fields.Datetime.now().strftime("%Y-%m-%d")
		file_fd, file_path = tempfile.mkstemp(suffix='.txt', prefix='Cash_Receipts_Details'+now)

		if self.env.user.company_id.fiscalyear_lock_date:
			self.env['cash.receipt'].with_context(lock_date=self.env.user.company_id.fiscalyear_lock_date,file_path=file_path).download_detail_file()
		else:
			self.env['cash.receipt'].with_context(file_path=file_path).download_detail_file()

		connection = self.env['sftp.connection'].search([('name','=', connection_name)], limit=1)
		connection.sftp_send(file_path)
		os.remove(file_path)