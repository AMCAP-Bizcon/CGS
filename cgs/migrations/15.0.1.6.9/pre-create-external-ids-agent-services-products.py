from odoo import api, SUPERUSER_ID

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    product_templates_to_link = [
        ('product_template_special_agent_service', 'Special Agent Service'),
        ('product_template_special_agent_service_dept_of_insurance', 'Special Agent Service - Dept Of Insurance'),
        ('product_template_special_agent_service_dept_of_insurance_subscription_renewal', 'Special Agent Service - Dept Of Insurance - Subscription Renewal'),
        ('product_template_special_agent_service_fmcsa', 'Special Agent Service - FMCSA'),
        ('product_template_special_agent_service_fmcsa_subscription_renewal', 'Special Agent Service - FMCSA - Subscription Renewal'),
        ('product_template_special_agent_service_charitable', 'Special Agent Service - Charitable'),
        ('product_template_special_agent_service_charitable_subscription_renewal', 'Special Agent Service - Charitable - Subscription Renewal'),
        ('product_template_contract_agent_services', 'Contract Agent Services'),
    ]

    tags_to_link = [
        ('additional_services', 'Additional Services'),
        ('special_representation', 'Special Representation'),
        ('enrollment', 'Enrollment')
    ]

    #Add external ids for products that already exist
    link_product_templates(env, product_templates_to_link)
    # Add external ids for product template tags that already exist
    link_product_template_tags(cr, tags_to_link)



def link_product_templates(env, product_templates_to_link):
    for xml_id, product_name in product_templates_to_link:
        product = env['product.template'].search([('name', '=', product_name)], limit=1)
        if product:
            existing = env['ir.model.data'].search([
                ('module', '=', 'cgs'),
                ('model', '=', 'product.template'),
                ('name', '=', xml_id)
            ], limit=1)
            if not existing:
                env['ir.model.data'].create({
                    'module': 'cgs',
                    'name': xml_id,
                    'model': 'product.template',
                    'res_id': product.id,
                    'noupdate': True,
                })

def link_product_template_tags(cr, tags_to_link):
    for xml_id, tag_name in tags_to_link:
        cr.execute("""
                SELECT id FROM cgs_product_template_tag
                WHERE name = %s
                LIMIT 1
            """, (tag_name,))
        row = cr.fetchone()
        if row:
            tag_id = row[0]
            # Check if external ID already exists
            cr.execute("""
                    SELECT id FROM ir_model_data
                    WHERE module = 'cgs'
                    AND name = %s
                    AND model = 'cgs.product.template.tag'
                    AND res_id = %s
                    LIMIT 1
                """, (xml_id, tag_id))
            if not cr.fetchone():
                # Create external ID
                cr.execute("""
                        INSERT INTO ir_model_data (module, name, model, res_id, noupdate)
                        VALUES ('cgs', %s, 'cgs.product.template.tag', %s, TRUE)
                    """, (xml_id, tag_id))