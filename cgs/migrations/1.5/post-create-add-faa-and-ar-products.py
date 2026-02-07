import logging
from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)
def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    products = {
         "product_template_faa_special_representation": "FAA Special Representation",
         "product_template_faa_special_representation_renewal": "FAA Special Representation Renewal",
    }
    for xml_id, product_name in products.items():
        # Search for the existing product template
        product = env["product.template"].search([("name", "=", product_name)], limit=1)
        if not product:
            # Create product
            _logger.info(f"Creating product: {product_name}")
            product = env["product.template"].create({
                'name': product_name,
                'type': 'service',
                'categ_id': env.ref("product.product_category_all").id,
                'subscription_type': 'periodic'
            })
        if product:
            # Check if an external ID already exists
            existing_ir_model_data = env["ir.model.data"].search([
                ("module", "=", 'cgs'),
                ("name", "=", xml_id),
                ("model", "=", "product.template"),
                ("res_id", "=", product.id)
            ], limit=1)
            if not existing_ir_model_data:
                # Create an external ID entry in ir.model.data
                env["ir.model.data"].create({
                    "module": 'cgs',
                    "name": xml_id,
                    "model": "product.template",
                    "res_id": product.id,
                    "noupdate": True,
                })
                _logger.info(f"Registered {xml_id} for product: {product_name}")
            else:
                _logger.info(f"Skipping {xml_id}, already registered")
        else:
            _logger.info(f"Product not found: {product_name}")