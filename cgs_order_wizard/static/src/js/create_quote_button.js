odoo.define('sale.oder.wizard.tree', function (require) {
"use strict";
    /**
     * Button 'Create' is replaced by Custom Button
    **/

    var ListController = require('web.ListController');
    var ListView = require('web.ListView');

    var viewRegistry = require('web.view_registry');

    var core = require('web.core');
    var ListController = require('web.ListController');
    ListController.include({
       renderButtons: function($node) {
       this._super.apply(this, arguments);
           if (this.$buttons) {
             var self = this;
             this.$buttons.on('click', '.o_list_create_quote_button', function () {
                self.do_action({
                    name: 'Quote Builder',
                    view_mode: 'form',
                    views: [[false, 'form']],
                    view_type: 'form',
                    res_model: 'cgs.order.wizard',
                    type: 'ir.actions.act_window',
                    target: 'new',
                });
            });
           }
        },
    });
});