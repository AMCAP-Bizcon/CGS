import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    products = {
        "product_template_reinstatement": "Reinstatement Domestic",
    }
    failed = []
    for xml_id, product_name in products.items():
        product = env["product.template"].search([("name", "=", product_name)])
        if len(product) > 1:
            wrong_product = env.ref(f"cgs.{xml_id}", raise_if_not_found=False)
            if wrong_product:
                product -= wrong_product
                env["ir.model.data"].search(
                    [("module", "=", "cgs"), ("name", "=", xml_id)],
                    limit=1,
                ).unlink()
                wrong_product.unlink()
            product = product[0]

        if product:
            existing_ir_model_data = env["ir.model.data"].search([
                ("model", "=", "product.template"),
                ("res_id", "=", product.id)
            ], limit=1)
            if existing_ir_model_data:
                existing_ir_model_data.name = xml_id
                existing_ir_model_data.module = 'cgs'
                existing_ir_model_data.noupdate = True
            else:
                env["ir.model.data"].create({
                    "module": 'cgs',
                    "name": xml_id,
                    "model": "product.template",
                    "res_id": product.id,
                    "noupdate": True,
                })
            _logger.info(f"Registered {xml_id} for product: {product_name}")
        else:
            failed.append(product_name)
    if failed:
        raise ValueError(failed)
