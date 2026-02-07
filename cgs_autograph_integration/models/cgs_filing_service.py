import base64
import io
import json
import logging
import requests
from datetime import datetime
import boto3

from odoo import models
from odoo.addons.cgs_autograph_integration.const import AUTOGRAF_STATUS_COMPLETE, \
    AUTOGRAF_STATUS_ERROR, AUTOGRAF_STATUS_EXCEPTION, AUTOGRAF_STATUS_IN_PROGRESS, AUTOGRAF_STATUS_OK, \
    AUTOGRAF_STATUS_NOT_AVAILABLE, \
    MAX_MESSAGES, AUTOGRAF_STATUS_DONE, PARTNER_AUTH_URL, PARTNER_UPDATE_ORDER_URL, PARTNER_STATUS_MAP, \
    PARTNER_S3_BUCKET_SUFFIX, WWI_BUSINESS_UNIT, \
    FILING_STATUS_MAP_WEBHOOK_STATUS, AUTOGRAF_STATUS_TRY_LATER, EVIDENCE_TYPE_MAP, \
    DISBURSEMENT_PAYMENT_METHOD_NOT_FOUND_EXCEPTION_MESSAGE, DISBURSEMENT_PAYMENT_METHOD_NOT_FOUND_EXCEPTION_CODE, \
    DISBURSEMENT_PAYMENT_METHOD_NOT_FOUND_EXCEPTION_CODE_TEXT

_logger = logging.getLogger(__name__)
from odoo.addons.cgs.const import FULFILLMENT_ACTION_REQUIRED_EVIDENCE_TYPES, EVIDENCE_TYPE_STATUSES

class CgsFilingService(models.Model):
    _name = 'cgs.filing.service'
    _description = 'Model to provide scheduled processes and actions related to sending and reeiving automated filings'

    def _filing_results(self, business_units=['WWI'], batch_size=50):
        '''
        Searches evidence and filing result messages and updates appropriate fulfillment task

        :return:
        '''

        if business_units is None:
            business_units = []
        s3 = boto3.client('s3')
        sqs = boto3.client('sqs')
        config = self.env['ir.config_parameter'].sudo()
        queue_url = config.get_param('cgs_autograph_integration.filing_results_queue')

        # max messages with sqs client is 10, so manage batch size using a count
        self._process_messages(batch_size, business_units, queue_url, s3, sqs)


    def _filing_results_partners(self, batch_size=10):
        '''
        Searches evidence and filing result messages and updates appropriate fulfillment task

        :return:
        '''

        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        s3 = boto3.client('s3')
        sqs = boto3.client('sqs', region_name=aws_region)
        # queue_url = config.get_param('cgs_autograph_integration.filing_results_queue')
        queue_url = config.get_param('cgs_autograph_integration.autograf_fulfillment_queue_url')

        # max messages with sqs client is 10, so manage batch size using a count
        self._process_messages(batch_size, queue_url, s3, sqs)

    def _filing_results_pdf_generate_documents(self, batch_size=10):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        s3 = boto3.client('s3')
        sqs = boto3.client('sqs', region_name=aws_region)
        # queue_url = config.get_param('cgs_autograph_integration.filing_results_queue')
        queue_url = config.get_param('cgs_autograph_integration.pdf_generate_queue_url')

        # max messages with sqs client is 10, so manage batch size using a count
        self._process_messages(batch_size, queue_url, s3, sqs)

    def _process_messages(self, batch_size, queue_url, s3, sqs):
        messages = self._get_messages(sqs, queue_url)
        if messages:
            for message in messages:
                try:
                    self._read_message(message, s3)
                    receipt_handle = message['ReceiptHandle']

                    sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt_handle)
                    self.env.cr.commit()
                except Exception as e:
                    message['errorMessage'] = str(e)
                    # Call the method to send the message to the dead letter queue
                    self._dead_letter_queue_for_fulfillment_message(message)
                    self.delete_message_from_fulfillment_queue(message['ReceiptHandle'])

                    _logger.error(f'Unable to processes autofiling message {message}', e)
        _logger.info('Filing result process complete')

    def _read_message(self, message, s3):
        _logger.info(f'Processing filing result message {message}')
        message_body = message["Body"]
        data = self._get_data(message_body)
        fulfillment_id = data.get('sourceFulfillmentId')
        fulfillment = None
        if fulfillment_id:
            fulfillment = self.env['cgs.fulfillment.workflow'].search([('id', '=', int(fulfillment_id))])
        else:
            item_number = data.get('sourceItemNumber')
            order_number = data.get('orderNumber')
            if item_number:
                fulfillment = self.env['cgs.fulfillment.workflow'].search([('item_number', '=', item_number)])
            elif order_number:
                order = self.env['sale.order'].search([('name', '=', order_number)])
                _logger.info(f"Found Kit order: {order}")
                fulfillment = order.get_kit_fulfillment()
                _logger.info(f"Kit fulfillment workflow id: {fulfillment}")


        if fulfillment:
            self._update_fulfillment_partners(fulfillment, data, s3)
        else:
            _logger.warning(f'Unable to find fulfillment record with id {fulfillment_id}')

    def _update_fulfillment(self, fulfillment, data, s3):
        filing_status = data.get('status')

        if filing_status == AUTOGRAF_STATUS_COMPLETE:
            values = {'status': 'ready_for_delivery', 'automation_status': 'complete'}

            message_evidence = data.get('evidence')
            if message_evidence:
                evidence = self._get_evidence(s3, message_evidence, fulfillment)
                fulfillment._add_evidence(evidence)

            fulfillment.update(values)
            _logger.info(f'Updating fulfillment {fulfillment.item_number} {fulfillment.name} to ready for delivery and '
                         f'automation complete')

        elif filing_status == AUTOGRAF_STATUS_ERROR:
            values = {'automation_status': 'error'}
            fulfillment.update(values)
            _logger.info(
                f'Updating fulfillment {fulfillment.item_number} {fulfillment.name} to automation status error')

    def _get_evidence(self, s3, message_evidence, fulfillment, evidence_type='annual_report'):
        bucket_name = message_evidence.get('bucketName')
        key = message_evidence.get('fileKey')
        bytes_buffer = io.BytesIO()
        s3.download_fileobj(Bucket=bucket_name, Key=key, Fileobj=bytes_buffer)
        evidence_data = base64.b64encode(bytes_buffer.getvalue())

        name = key
        attachment = self.env['ir.attachment'].create({
            'name': name,
            'type': 'binary',
            'datas': evidence_data,
            'store_fname': name,
            'res_model': 'cgs.entity.evidence',
            's3_path': key,
            # 'res_id': evidence.id,
            # 'mimetype': 'application/x-pdf'
        })

        evidence = self.env['cgs.entity.evidence'].create({
            'jurisdiction_id': fulfillment.order_line_id._get_juridsiction().id,
            'entity_id': fulfillment.entity_id.id,
            'attachment_ids': [attachment.id],
            'type': evidence_type,
            'fulfillment_workflow_id': fulfillment.id
        })
        return evidence

    def _get_data(self, message_body):
        return json.loads(message_body)

    def _get_messages(self, sqs, queue_url):
        response = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=MAX_MESSAGES)
        return response.get('Messages', [])

    def _update_fulfillment_partners(self, fulfillment, data, s3):
        status_updated = False
        accepted_entity_name = data.get('stateAcceptedEntityName')
        max_sos_timeout_retry_exceeded = data.get('maxSOSTimeoutRetryExceeded')
        if not fulfillment.is_submitted_for_automation:
            fulfillment.is_submitted_for_automation = True
        if max_sos_timeout_retry_exceeded:
            chatter_message = (f"The filing bot has exceeded the timeout retry limit. Changing automation status to "
                               f"manual.")
            fulfillment._get_subtask().message_post(body=chatter_message)
        if accepted_entity_name:
            if accepted_entity_name != fulfillment.entity_id.name:
                fulfillment.entity_id.failed_entity_name = fulfillment.entity_id.name
                fulfillment.entity_id.name = accepted_entity_name
        is_latest_message = True
        message_timestamp = data.get('timestamp')
        message_date_time = datetime.fromisoformat(message_timestamp[:-1])
        if fulfillment.automation_status_timestamp:
            if message_date_time < fulfillment.automation_status_timestamp:
                is_latest_message = False

        if is_latest_message:

            # Update CID and PIN
            cid = data.get('cidNumber')
            pin = data.get('pinNumber')
            tracking_number = data.get('trackingNumber')
            carrier_service = data.get('carrierService')
            if cid and pin:
                fulfillment.cid = cid
                fulfillment.pin = pin

                # Trigger automation
                if fulfillment.status in ['ready', 'action_required', 'waiting_for_client', 'cancelled']:
                    request_data = fulfillment.order_id._get_order(event='order-resubmit')
                    subtask = fulfillment._get_subtask()
                    request_data = subtask._get_order_data(fulfillment, request_data)
                    fulfillment.order_id._send_to_event_bridge(request_data)

            filing_status = data.get('status')
            fulfillment_unit_object = fulfillment._get_subtask()
            log_note = data.get('logNote')
            if fulfillment_unit_object and log_note:
                fulfillment_unit_object.message_post(body=log_note)

            if filing_status == AUTOGRAF_STATUS_COMPLETE:
                if 'payeeName' in data and data['payeeName'] != '' and 'paymentMethodName' in data and data['paymentMethodName'] != '':
                    self.add_disbursement_details(data, fulfillment)
                values = {
                    'status': 'waiting_for_state',
                    'automation_status': 'complete',
                    'automation_status_timestamp': message_date_time,
                    'automation_exception_message': '',
                    'automation_exception_code': '',
                    'automation_exception_code_text': ''
                }
                fulfillment.write(values)
                status_updated = True
                _logger.info(f'Updating fulfillment {fulfillment.item_number} {fulfillment.name} to complete and '
                             f'automation complete')

            elif filing_status == AUTOGRAF_STATUS_DONE:
                if 'einNumber' in data and data['einNumber'] != '':
                    ein_number = data.get('einNumber')
                    fulfillment.entity_id._update_ein(ein_number)

                if 'coaFilingDate' in data and data['coaFilingDate'] != '':
                    fulfillment_unit_object.write({
                        'coa_filing_date': datetime.strptime(data['coaFilingDate'], "%Y-%m-%d")
                    })

                if data.get('productType') == 'FORMATION':
                    if 'stateFileNumber' in data and data['stateFileNumber'] != '':
                        fulfillment_unit_object.update_document_values(document_number=data['stateFileNumber'],
                                                                       filing_date=datetime.strptime(data['dateFiled'],
                                                                                                     "%Y-%m-%d"))

                message_evidence = data.get('evidence')
                evidence = None
                evidence_type = None
                if message_evidence:
                    evidence_type = message_evidence.get('evidenceType', None)
                    product_type = data.get('productType')

                    evidence_type_matches = False
                    for etype, _ in EVIDENCE_TYPE_STATUSES:
                        if etype == evidence_type:
                            evidence_type_matches = True
                            break

                    if evidence_type_matches:
                        _logger.warning(f'Evidence type "{evidence_type}" not found in mapping list. Evidence will be saved without type.')
                        evidence = self._get_evidence(s3, message_evidence, fulfillment, evidence_type)
                    elif product_type in EVIDENCE_TYPE_MAP:
                        evidence_type = EVIDENCE_TYPE_MAP[product_type]
                        evidence = self._get_evidence(s3, message_evidence, fulfillment, evidence_type)
                    else:
                        evidence = self._get_evidence(s3, message_evidence, fulfillment)
                    fulfillment._add_evidence(evidence)

                documents = data.get('documents', [])
                if documents and len(documents):
                    evidence_type = self._attach_documents(documents, fulfillment, s3)
                values = {
                    'status': self._get_fulfilment_status_for_autograf_evidence(evidence_type),
                    'automation_status': 'complete',
                    'automation_status_timestamp': message_date_time,
                    'automation_exception_message': '',
                    'automation_exception_code': '',
                    'automation_exception_code_text': ''
                }
                # Removed override: WCL with evidence now uses default status (ready_for_delivery)
                # Previously was set to 'complete', but now follows standard evidence handling
                if tracking_number:
                    values['tracking_number'] = tracking_number
                if carrier_service:
                    values['carrier_service'] = carrier_service
                fulfillment.write(values)
                fulfillment._change_entity_status()
                status_updated = True

            elif filing_status == AUTOGRAF_STATUS_EXCEPTION:
                status_Message = data.get('statusMessage')
                is_error_screenshot_present = data.get('errorScreenshotPresent', False)
                values = {
                    'automation_status': 'error',

                    # 'status': 'waiting_for_client' if int(data.get('exceptionCode')) < 500 else 'waiting_for_state',
                    # Per https://corpcreations.atlassian.net/browse/GLXY-1697
                    # All automation exceptions should result in action required status the commented line above
                    # may be useful in the future to handle differently based on type of error/code
                    'status': 'action_required',

                    'automation_status_timestamp': message_date_time,
                    'automation_exception_message': status_Message,
                    'automation_exception_code': str(data.get('exceptionCode')),
                    'automation_exception_code_text': data.get('exceptionMessageCode'),
                    'is_error_screenshot_present': is_error_screenshot_present
                }
                fulfillment.write(values)
                status_updated = True
                _logger.info(
                    f'Updating fulfillment {fulfillment.item_number} {fulfillment.name} to automation status error. and Brief Exception Message :  {status_Message} ')

            elif filing_status == AUTOGRAF_STATUS_IN_PROGRESS:
                values = {'status': 'ready', 'automation_status': 'in_progress',
                          'automation_status_timestamp': message_date_time}
                fulfillment.write(values)
                status_updated = True
                _logger.info(
                    f'Updating fulfillment {fulfillment.item_number} {fulfillment.name} to Waiting for State and 'f' automation In Progress')

            elif filing_status == AUTOGRAF_STATUS_OK:
                values = {'status': 'ready', 'automation_status': 'in_progress',
                          'automation_status_timestamp': message_date_time}
                fulfillment.write(values)
                status_updated = True
                _logger.info(
                    f'Updating fulfillment {fulfillment.item_number} {fulfillment.name} to Ready and 'f' automation status to Ready')

            elif filing_status == AUTOGRAF_STATUS_NOT_AVAILABLE:
                values = {'status': 'ready', 'automation_status': 'none',
                          'automation_status_timestamp': message_date_time}
                fulfillment.write(values)
                status_updated = True
                _logger.info(
                    f'Updating fulfillment {fulfillment.item_number} {fulfillment.name} to Cancelled and 'f' automation status to Error')

            elif filing_status == AUTOGRAF_STATUS_TRY_LATER:
                values = {'status': 'waiting_for_state', 'automation_status': 'try_later',
                          'automation_status_timestamp': message_date_time}
                fulfillment.write(values)
                status_updated = True
                _logger.info(
                    f'Updating fulfillment {fulfillment.item_number} {fulfillment.name} to Cancelled and 'f' automation status to Error')

            else:
                _logger.info(
                    f'Updating fulfillment : unable to get  status')
        else:
            _logger.info(
                f'Updating fulfillment : old fulfillment message')

        if status_updated:
            fulfillment._get_subtask()._webhook_conditions(fulfillment.status, fulfillment,
                                                           fulfillment.automation_status)

    def _attach_documents(self, documents, fulfillment, s3):
        document_type = None
        for document in documents:
            document_type = document.get('documentType', None)
            evidence = self._get_evidence(s3, document, fulfillment, document_type)
            fulfillment._add_evidence(evidence)
        return document_type

    def add_disbursement_details(self, data, fulfillment):
        payee_id = self.env['cgs.fulfillment.payee'].search([('name', '=', data['payeeName'])])
        if not payee_id:
            payee_id = self.env['cgs.fulfillment.payee'].create({
                'name': data['payeeName']
            })
        payment_method_id = self.env['cgs.fulfillment.payment.method'].search([
            ('name', '=', data['paymentMethodName']),
            ('company_id', '=', fulfillment.company_id.id)
        ])
        if not payment_method_id:
            payment_method_id = self.env['cgs.fulfillment.payment.method'].create({
                'name': data['paymentMethodName'],
                'company_id': fulfillment.company_id.id
            })
        payment_date = ''
        if 'paymentDate' in data and data['paymentDate']:
            payment_date = datetime.strptime(data['paymentDate'], "%Y-%m-%d")
        vals = {
            'payment_method_id': payment_method_id.id,
            'date': payment_date,
            'amount': data.get('amountPaid'),
            'payee_id': payee_id.id,
            'fulfillment_workflow_id': fulfillment.id,
            'company_id' : fulfillment.company_id.id
        }
        self.env['cgs.fulfillment.disbursement'].create(vals)

    def _get_partner_messages(self):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        sqs = boto3.client('sqs', region_name=aws_region)
        queue_url = config.get_param('cgs_autograph_integration.queue_url')
        response = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10)
        return response.get('Messages', [])

    def _delete_partner_message(self, handle):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        sqs = boto3.client('sqs', region_name=aws_region)
        queue_url = config.get_param('cgs_autograph_integration.queue_url')
        sqs.delete_message(
            QueueUrl=queue_url,
            ReceiptHandle=handle
        )

    def _get_order_update_messages(self):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        sqs = boto3.client('sqs', region_name=aws_region)
        queue_url = config.get_param('cgs_autograph_integration.update_order_queue_url')
        response = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10)
        return response.get('Messages', [])

    def _delete_order_update_message(self, handle):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        sqs = boto3.client('sqs', region_name=aws_region)
        queue_url = config.get_param('cgs_autograph_integration.update_order_queue_url')
        sqs.delete_message(
            QueueUrl=queue_url,
            ReceiptHandle=handle
        )

    def _send_create_order_error(self, message):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.create_order_exception_sns_region')
        sns = boto3.client('sns', region_name=aws_region)
        sns_arn = config.get_param('cgs_autograph_integration.create_order_exception_sns_arn')
        res = sns.publish(
            TargetArn=sns_arn,
            Message=json.dumps({'default': json.dumps(message)}),
            MessageStructure='json'
        )

    def _dead_letter_queue_for_fulfillment_message(self, message):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.dead_letter_queue_for_fulfillment_message_sns_region')
        sns = boto3.client('sns', region_name=aws_region)
        sns_arn = config.get_param('cgs_autograph_integration.dead_letter_queue_for_fulfillment_message_sns_arn')
        res = sns.publish(
            TargetArn=sns_arn,
            Message=json.dumps({'default': json.dumps(message)}),
            MessageStructure='json'
        )
        _logger.info("Message sent to dead letter queue: %s", res)

    def delete_message_from_fulfillment_queue(self, handle):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        sqs = boto3.client('sqs', region_name=aws_region)
        queue_url = config.get_param('cgs_autograph_integration.autograf_fulfillment_queue_url')
        sqs.delete_message(
            QueueUrl=queue_url,
            ReceiptHandle=handle
        )

    def _get_order_cancel_messages(self):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        sqs = boto3.client('sqs', region_name=aws_region)
        queue_url = config.get_param('cgs_autograph_integration.cancel_order_queue_url')
        response = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10)
        return response.get('Messages', [])

    def _delete_order_cancel_message(self, handle):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        sqs = boto3.client('sqs', region_name=aws_region)
        queue_url = config.get_param('cgs_autograph_integration.cancel_order_queue_url')
        sqs.delete_message(
            QueueUrl=queue_url,
            ReceiptHandle=handle
        )

    def _get_fulfilment_status_for_autograf_evidence(self, evidence_type):
        if any(evidence_type == item[0] for item in FULFILLMENT_ACTION_REQUIRED_EVIDENCE_TYPES):
            return 'action_required'
        return 'ready_for_delivery'
