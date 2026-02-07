# -*- coding: utf-8 -*-
import base64

from odoo import api, fields, models

DEFAULT_RECEIPTS_HEADERS_FILE_NAME = "Cash_Receipts_Header.txt"
DEFAULT_RECEIPTS_DETAILS_FILE_NAME = "Cash_Receipts_Details.txt"


class CashReceipt(models.TransientModel):
	_name = "cash.receipt"
	_description = "Cash Receipt"

	lock_date = fields.Date(string="Lock Date", readonly=False)
	text_file = fields.Binary("Cash_Receipts_Binary_File")

	@api.model
	def default_get(self, fields):
		res = super(CashReceipt, self).default_get(fields)
		res.update({'lock_date': self.env.user.company_id.fiscalyear_lock_date})
		return res

	@staticmethod
	def get_max_19_char_string(your_string):
		return your_string[:19].strip()

	def get_account_moves_for_chash_receipts(self, lock_date):
		domain = [
			('date', '<=', lock_date),
			('display_type', 'not in', ('line_section', 'line_note')),
			('move_id.journal_id.type', 'in', ['bank', 'cash']),
			('move_id.state', '=', 'posted')
		]
		config = self.env['ir.config_parameter'].sudo()
		company_ids_to_process = [i for i in map(int, config.get_param(
			'cgs.company_ids_for_receipts_reports').split(','))]
		if company_ids_to_process:
			domain.append(('company_id', 'in', company_ids_to_process))
		return self.env["account.move.line"].search(domain).move_id

	def download_header_file(self):
		lock_date = self._context.get('lock_date', self.lock_date)
		move_ids = self.get_account_moves_for_chash_receipts(lock_date)

		# For Create Cash_Receipts_Header File
		file_name = self._context.get('file_path', DEFAULT_RECEIPTS_HEADERS_FILE_NAME)
		cash_receipts_header = open(file_name, "w+")

		cash_receipts_header.write("company_code|date_applied|document_1|home_currency_code|journal_description|journal_code\n")
		for move in move_ids:
			# company_code
			cash_receipts_header.write(move.company_id.business_unit_code)
			# date_applied
			if move.date:
				cash_receipts_header.write("|%s" % move.date.strftime("%Y/%m/%d"))
			else:
				cash_receipts_header.write("|")
			# document_1
			cash_receipts_header.write("|GLY0000001")
			# home_currency_code
			cash_receipts_header.write("|%s" % move.company_currency_id.name)
			# journal_description
			cash_receipts_header.write("|%s %s" % (self.get_max_19_char_string(move.journal_id.name), lock_date.strftime("%Y/%m/%d")))
			# journal_code
			cash_receipts_header.write("|GJ\n")
		cash_receipts_header.close()

		# Check if call for upload file then return true
		if self._context.get('file_path'):
			return True

		# For Download Cash_Receipts_Header.txt File
		header_data = open(file_name, "r").read()
		self.text_file = base64.b64encode(header_data.encode('utf-8'))

		return {
			'type': 'ir.actions.act_url',
			'url': '/web/content/cash.receipt/%s/text_file/%s?download=true' % (self.id, "Cash_Receipts_Header.txt"),
			}

	def download_detail_file(self):
		lock_date = self._context.get('lock_date', self.lock_date)
		move_ids = self.get_account_moves_for_chash_receipts(lock_date)

		# For Create Cash_Receipts_Details
		file_name = self._context.get('file_path', DEFAULT_RECEIPTS_DETAILS_FILE_NAME)
		cash_receipts_details = open(file_name, "w+")

		cash_receipts_details.write("company_code|sequence_id|account_code|description|document_1|document_2|reference_code|balance|customer_code|expense_code|service_code|reference_code2|units|shortchar01\n")
		sequence_id = 0
		for move in move_ids:
			for move_line in move.invoice_line_ids:
				# company_code
				cash_receipts_details.write(move.company_id.business_unit_code)
				# sequence_id
				sequence_id = sequence_id + 1
				cash_receipts_details.write("|%i" % sequence_id)
				# account_code
				if move_line.account_id.user_type_id.name == 'Bank and Cash':
					cash_receipts_details.write("|7010000000000")
				elif move_line.account_id.user_type_id.name == 'Receivable':
					cash_receipts_details.write("|7008030000000")
				else:
					cash_receipts_details.write("|")
				# description
				cash_receipts_details.write("|%s %s" % (self.get_max_19_char_string(move_line.journal_id.name), lock_date.strftime("%Y/%m/%d")))
				# document_1
				cash_receipts_details.write("|GLY0000001")
				# document_2
				cash_receipts_details.write("|")
				# reference_code
				cash_receipts_details.write("|")
				# balance
				cash_receipts_details.write("|%.2f" % move_line.balance)
				# customer_code
				cash_receipts_details.write("|")
				# expense_code
				cash_receipts_details.write("|")
				# service_code
				cash_receipts_details.write("|")
				# reference_code2
				cash_receipts_details.write("|")
				# units
				cash_receipts_details.write("|")
				# shortchar01
				cash_receipts_details.write("|\n")
		cash_receipts_details.close()

		# Check if call for upload file then return true
		if self._context.get('file_path'):
			return True

		# For Download Cash_Receipts_Details.txt File
		detail_data = open(file_name, "r").read()
		self.text_file = base64.b64encode(detail_data.encode('utf-8'))

		return {
			'type': 'ir.actions.act_url',
			'url': '/web/content/cash.receipt/%s/text_file/%s?download=true' % (self.id, "Cash_Receipts_Details.txt"),
			}