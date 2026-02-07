odoo.define('cgs_account.BasicView', function (require) {
"use strict";

    var session = require('web.session');
    var BasicView = require('web.BasicView');
    BasicView.include({
            init: function(viewInfo, params) {
                var self = this;
                this._super.apply(this, arguments);
                var model = ["res.partner","product.template"].includes(self.controllerParams.modelName) ? true : false;

                if(model) {
                    session.user_has_group('base.group_system').then(function(has_group) {
                        if(!has_group) {
                            var toolbar = {};
                            // Hack to exclude some actions from being removed.
                            if (viewInfo?.toolbar?.action) {
                                toolbar.action = viewInfo.toolbar.action.filter(
                                    (item) => item.name === "Manage MOTO Cards" || item.name === "Enable Renewal Communications" || item.name === "Disable Renewal Communications",
                                );
                            }
                            // End of Hack
                            self.controllerParams.toolbarActions = toolbar;
                            self.controllerParams.archiveEnabled = false;
                        }
                    });
                }
            },
    });
});