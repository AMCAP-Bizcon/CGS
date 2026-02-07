# CGS Odoo Modules

This project contains modules intended to be deployed to Odoo 15.

## Project Setup

These steps assume you will use IntelliJ as an IDE for this project.

1.  Follow the instructions in the base project README to setup a local docker based Odoo instance

2.  Clone the odoo stubs project and add odoo stubs and the odoo source to the project configuration as documented here.  https://github.com/trinhanhngoc/odoo-stubs

3.  In IntelliJ, navigate to Preferences -> Plugins.  Search for the PyCharm Odoo plugin and install.

4.  To run Odoo locally and in debug mode, create an IntelliJ Run configuration using the following settings **Update the odoo path and working directory path.  The parameters assume you have created a local odoo database named odoo**.

```
Script path: /path/to/cgs_odoo/odoo-bin
Parameters: --limit-memory-hard 0 --db_user=odoouser --db_password=Password1! --db_host=localhost --db_port=5432 --addons-path=/path/to/cgs_odoo/addons,custom-addons,third-party-addons --update sale_product_multi_add,code_backend_theme,cgs_account,cgs_entity,cgs,cgs_fulfillment,cgs_discount --dev all --xmlrpc-port 8069 -d cgs5 --db-filter .*
Working directory: /path/to/cgs-odoo-modules
Environmental variables: ANTIVIRUS_ENABLED=false
```

## JIRA
1.  https://corpcreations.atlassian.net/browse/RUBY

## Visual Documentation
1. Accounts & Orders - https://9iz09e.axshare.com
2. Fulfillment - https://32gx3h.axshare.com
3. Entities - https://yf7oa7.axshare.com
4. Invoicing - https://nvkw0z.axshare.com


## Coding Guidelines

1.  https://www.odoo.com/documentation/15.0/developer/misc/other/guidelines.html  
2.  https://www.python.org/dev/peps/pep-0008/

## Odoo Developer Tutorial

* https://www.odoo.com/documentation/15.0/developer/howtos/rdtraining.html

    
