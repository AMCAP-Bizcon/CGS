odoo.define('cgs_fulfillment.list_controller', function (require) {
"use strict";
    const ListController = require('web.ListController');

    ListController.include({
         /**
         * Override the row click behavior to open the related record's form view
         * and handle navigation through different models.
         */
        _onOpenRecord: function (event) {
            event.stopPropagation();
            // Get the current model name
            const modelName = this.modelName;
            // Only apply this behavior to the "cgs.fulfillment.workflow" model
            if (modelName === 'cgs.fulfillment.workflow') {
                this._openRelatedRecord(event.data.id);
            } else {
                this._super.apply(this, arguments);
            }
        },

        /**
         * Open the subtask record based on the workflow ID.
         */
        _openRelatedRecord: function (workflowId, stack_position) {
            const self = this;

            const record = this.model.get(workflowId);
            const workflows = this.renderer.state.res_ids;
            const currentIndex = workflows.findIndex(id => id === record.res_id);

            const relatedModel = record.data.subtask_model;
            const relatedResId = record.data.subtask_id;

            if (relatedModel && relatedResId) {
                // Get the paging info
                const size = workflows.length;
                const pagingInfo = {
                    currentMinimum: currentIndex + 1,
                    limit: 1,
                    size: size
                };
                var options = {forcePagingInfo: pagingInfo};

                //Prevent from keep adding steps to the breadcrumbs.
                if (stack_position) {
                    options = _.extend({}, options, {stackPosition: stack_position});
                }

                // Define action to open the related record's form view
                const parentContext = self.initialState.context || {};
                const action = {
                    type: 'ir.actions.act_window',
                    res_model: relatedModel,  // Open the related model
                    res_id: relatedResId,  // The ID of the related record
                    view_mode: 'form',
                    views: [[false, 'form']],  // Define the view type
                    target: 'current',
                    context: _.extend({}, parentContext, options),
                };

                // Get the prev and next indexes for navigation buttons.
                var nextIndex = currentIndex + 1;
                if (nextIndex >= size) {
                    nextIndex = 0;
                }
                var prevIndex = currentIndex - 1;
                if (prevIndex < 0) {
                    prevIndex = size - 1;
                }

                // Execute the action and handle the result
                this.do_action(action, options).then(function () {
                    if (size > 1){
                        self._bindNavigationButtons(workflows[prevIndex], workflows[currentIndex], workflows[nextIndex]);
                    }
                });
            } else {
                throw new Error("The subtask id and model are required in order of be able of open the related fulfillment.");
            }
        },

        /**
         * Bind the navigation buttons to handle navigating through mail.message records.
         */
        _bindNavigationButtons: function (prev_id, current_id, next_id) {
            const self = this;
            // XXX: Replacing the Next button. Because I couldn't unbind the previous event handlers.
            var nextButton = $('.o_pager_next');
            nextButton.replaceWith('<button accesskey="n" aria-label="Next page" title="Next page" tabindex="-1" class="fa fa-chevron-right btn btn-secondary rounded-right custom_pager_next"/>')
            $('.custom_pager_next').on('click', function (event) {
                next_id = self._getResId(next_id);
                self._openRelatedRecord(next_id, "replaceCurrentAction");
            });
            // XXX: Replacing the Reload button. Because I couldn't unbind the previous event handlers.
            var reloadButton = $(".o_pager_reload");
            reloadButton.replaceWith('<button type="button" accesskey="r" aria-label="Reload" title="Reload" tabindex="-1" class="fa fa-refresh btn btn-secondary custom_pager_reload rounded"/>');
            $(".custom_pager_reload").on("click", function (event) {
                current_id = self._getResId(current_id);
                self._openRelatedRecord(current_id, "replaceCurrentAction");
            });
            // XXX: Replacing the Previous button. Because I couldn't unbind the previous event handlers.
            var prevButton = $('.o_pager_previous');
            prevButton.replaceWith('<button accesskey="p" aria-label="Previous page" title="Previous page" tabindex="-1" class="fa fa-chevron-left btn btn-secondary rounded-left custom_pager_previous"/>')
            $('.custom_pager_previous').on('click', function () {
                prev_id = self._getResId(prev_id);
                self._openRelatedRecord(prev_id, "replaceCurrentAction");
            });
        },

        /**
         * Get the 'cgs.fulfillment.workflow' res_id for the record id.
         */
        _getResId: function (id) {
            return Object.values(this.model.localData).find(
            (obj) => obj.res_id === id && obj.model === 'cgs.fulfillment.workflow'
            ).id;
        },
    });
});


