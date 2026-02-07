odoo.define('cgs_portal.portal_partner_order', function (require) {
'use strict';

const publicWidget = require('web.public.widget');
const core = require('web.core');
const Dialog = require('web.Dialog');
const _t = core._t;

publicWidget.registry.portalPartnerOrder = publicWidget.Widget.extend({
    selector: '#partner_order_content',
    events: {
        'click .js_remove_line': '_onDeleteClick',
        'click .js_cancel_order': '_onCancelClick',
        'click .js_remove_governance': '_onRemoveGovernanceClick',
    },

    start: function () {
        this._super.apply(this, arguments);
    },

    //--------------------------------------------------------------------------
    // Handlers
    //--------------------------------------------------------------------------
    /**
      * Delete the order line item
      *
      * @private
      */
    _onDeleteClick: function (event) {
        Dialog.confirm(
            this,
            _t("Are you sure you want to remove this order line item?"),
            {
                confirm_callback: async () => {
                    event.preventDefault();
                    event.stopPropagation();
                    let self = this, $target = $(event.currentTarget);
                    var lineId = $target.data("lineId");
                    await this._rpc({
                        route: '/my/partner/orders/lines/' + lineId,
                    });

                    // remove the element so we do not need to refresh the page
                    $target.closest('tr').remove();
                }
            },
        );
    },
     /**
          * Delete the order line item
          *
          * @private
          */
        _onCancelClick: function (event) {
            Dialog.confirm(
                this,
                _t("Are you sure you want to cancel this order?"),
                {
                    confirm_callback: async () => {
                        event.preventDefault();
                        event.stopPropagation();
                        let self = this, $target = $(event.currentTarget);
                        var orderId = $target.data("orderId");
                        await this._rpc({
                            route: '/my/partner/orders/'+ orderId + '/cancel',
                        });

                        window.location.reload();
                    }
                },
            );
        },
    /**
     * Remove the governance appointee
     *
     * @private
     */
    _onRemoveGovernanceClick: function (event) {
        Dialog.confirm(
            this,
            _t("Are you sure you want to remove this appointee?"),
            {
                confirm_callback: async () => {
                    event.preventDefault();
                    event.stopPropagation();
                    let self = this, $target = $(event.currentTarget);
                    var orderId = $target.data("orderId");
                    var governanceId = $target.data("governanceId");
                    await this._rpc({
                        route: '/my/partner/fulfillments/appointee/' + orderId + '/' + governanceId + '/remove',
                    });

                    // remove the element so we do not need to refresh the page
                    $target.closest('tr').remove();
                }
            },
        );
    }


});

return publicWidget.registry.portalRemoveOrder;

});
