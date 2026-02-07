odoo.define('cgs.FormRenderer', function (require) {
"use strict";

    var FormRenderer = require('web.FormRenderer');
    var pyUtils = require('web.py_utils');

    FormRenderer.include({
        /**
         * Override to handle dynamic page titles
         */
        _renderTagNotebook: function (node) {
            var $notebook = this._super.apply(this, arguments);
            // Process each page for dynamic titles
            var pages = node.children;
            for (var i = 0; i < pages.length; i++) {
                var page = pages[i];
                if (page.tag === 'page') {
                    var evalString = page.attrs.eval_string;
                    if (evalString) {
                        this._processDynamicPageTitle(page, $notebook, i, evalString);
                    }
                }
            }
            return $notebook;
        },
        /**
         * Process dynamic page title based on eval_string
         */
        _processDynamicPageTitle: function (pageNode, $notebook, pageIndex, evalString) {
            console.log('page', pageNode, $notebook, pageIndex, evalString)
            try {
                var context = this._getEvaluationContext();
                var title = pyUtils.py_eval(evalString, context);
                if (title) {
                    var $pageTab = $notebook.find('.nav-link').eq(pageIndex);
                    if ($pageTab.length) {
                        $pageTab.text(title);
                    }
                }
            } catch (error) {
                console.warn('Error evaluating dynamic page title:', error);
            }
        },
        /**
         * Get evaluation context for dynamic expressions
         */
        _getEvaluationContext: function () {
            var context = {
                'record': this.state.data,
                'context': this.state.context || {},
            };

            // Add field values to context
            if (this.state.data) {
                for (var fieldName in this.state.data) {
                    context[fieldName] = this.state.data[fieldName];
                }
            }
            return context;
        },
    });
});
