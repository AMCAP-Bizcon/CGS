/** @odoo-module **/
/**
 * @summary Batch Processing Enhancement for Action Service
 * 
 * MAIN PURPOSE:
 * Extends Odoo's action service to support long-running server operations by splitting
 * them into multiple RPC calls with progress tracking. This prevents timeout errors and
 * provides users with real-time progress feedback during extended operations.
 * 
 * PROBLEM SOLVED:
 * Traditional button actions execute as a single RPC call. Long-running operations
 * (data processing, bulk updates, etc.) can timeout or freeze the UI. This module
 * allows splitting the operation into batches that complete within normal timeout limits.
 * 
 * HOW IT WORKS:
 * 1. User clicks a button with `do_batches: true` in the button context
 * 2. The patched doActionButton intercepts the call and enables batch mode
 * 3. UI is blocked to prevent accidental interactions during processing
 * 4. Initial RPC call is made to start the batch operation
 * 5. Server returns execution_info with:
 *    - progress (0-1): Current completion percentage
 *    - progress_report: Optional HTML describing what was processed
 *    - unfinished (boolean): Whether more batches remain
 * 6. If unfinished === true, another RPC call is made with the previous response context
 * 7. Progress bar and report are updated in the UI
 * 8. Loop continues until unfinished === false (operation complete)
 * 9. Final action response is processed (window close, form reload, etc.)
 * 10. UI is unblocked, allowing user interactions to resume
 * 
 * USAGE EXAMPLE (Server-side Python):
 * ```python:
 * def confirm_button(self):
 *     pending_records = self.filtered(lambda item: item.ready_to_be_confirmed)
 *     batch_to_confirm = pending_records[:batch_size or 1]
 *     batch_to_confirm.confirm()
 *     return {
 *         'type': 'ir.actions.act_window_close',
 *         'context': {
 *             'execution_info': {
 *                 'progress': 1 - len(pending_records - pending_records)/len(self),
 *                 'progress_report': f'<p>{len(self) - len(pending_records - pending_records)/}/{len(self)}</p>',
 *                 'unfinished': True
 *             }
 *         }
 *     }
 * ```
 *
 * USAGE EXAMPLE (XML Button):
 * ```html:
 * <button name="confirm_button" type="object" string="Confirm"
 *     context="{'do_batches': true}" class="oe_highlight"/>
 *```
 *
 *  KEY FEATURES:
 *  - Prevents timeout errors by splitting operations into multiple RPC calls
 *  - Maintains response context between calls for state persistence
 *  - Handles race conditions with KeepLast utility for rapid button clicks
 *  - Real-time progress bar with percentage display (0-100%)
 *  - HTML-enabled progress reports for detailed status updates
 *  - Blocks UI during processing to prevent accidental interactions
 *  - Graceful error handling with automatic UI cleanup
 *  - Visual delay before unblocking for clear completion feedback
 * 
 * @see {@link https://github.com/odoo/odoo/blob/15.0/addons/web/static/src/webclient/actions/action_service.js}
 */

import { actionService } from "@web/webclient/actions/action_service";
import { makeContext } from "@web/core/context";
import { evaluateExpr } from "@web/core/py_js/py";
import { KeepLast } from "@web/core/utils/concurrency";

/**
 * Regex pattern to filter context keys that are specific to the current action.
 * These keys should not be passed to the next action to avoid conflicts.
 * Copied from Odoo's action_service.js
 */
const CTX_KEY_REGEX = /^(?:(?:default_|search_default_|show_).+|.+_view_ref|group_by|group_by_no_leaf|active_id|active_ids|orderedBy)$/;

const originalStart = actionService.start;

/**
 * Patches the action service to support batch processing for button actions.
 * This allows server-side long-running operations to be split into multiple
 * RPC calls with progress tracking via the execution_info context.
 */
actionService.start = function(env) {
    const actionManager = originalStart(env);
    const originalDoActionButton = actionManager.doActionButton;
    const keepLast = new KeepLast();

    /**
     * Performs the RPC call for an object-type button action.
     * Handles argument parsing and action response normalization.
     * 
     * @param {Object} params - Button parameters (resId, resIds, name, resModel, args, etc.)
     * @param {Object} responseContext - Context from previous RPC response for batch processing
     * @returns {Promise<Object>} The action object returned by the server
     */
    const doActionButtonRPC = async (params, responseContext = {}) => {
        const context = makeContext([responseContext, params.context, params.buttonContext]);
        // COPIED FROM odoo/addons/web/static/src/webclient/actions/action_service.js:1164-1187
        let args = params.resId ? [[params.resId]] : [params.resIds];
        if (params.args) {
            let additionalArgs;
            try {
                // warning: quotes and double quotes problem due to json and xml clash
                // maybe we should force escaping in xml or do a better parse of the args array
                additionalArgs = JSON.parse(params.args.replace(/'/g, '"'));
            } catch (e) {
                console.error("Could not JSON.parse arguments", params.args);
            }
            args = args.concat(additionalArgs);
        }
        const callProm = env.services.rpc("/web/dataset/call_button", {
            args,
            kwargs: { context },
            method: params.name,
            model: params.resModel,
        });
        let action = await keepLast.add(callProm);
        action =
            action && typeof action === "object"
                ? action
                : { type: "ir.actions.act_window_close" };
        // END OF COPY
        return action;
    };

    /**
     * Processes and executes the action returned from the button RPC call.
     * Handles context merging, effects, and action execution.
     * 
     * @param {Object} params - Button parameters
     * @param {Object} action - Action object from server response
     * @returns {Promise<void>}
     * COPIED FROM odoo/addons/web/static/src/webclient/actions/action_service.js:1200-1222
     */
    const handleActionResponse = async (params, action) => {
        // COPIED FROM odoo/addons/web/static/src/webclient/actions/action_service.js:1200-1222
        let currentCtx = {};
        for (const key in params.context) {
            if (key.match(CTX_KEY_REGEX) === null) {
                currentCtx[key] = params.context[key];
            }
        }
        const activeCtx = { active_model: params.resModel };
        if (params.resId) {
            activeCtx.active_id = params.resId;
            activeCtx.active_ids = [params.resId];
        }
        action.context = makeContext([currentCtx, params.buttonContext, activeCtx, action.context]);
        // in case an effect is returned from python and there is already an effect
        // attribute on the button, the priority is given to the button attribute
        const effect = params.effect ? evaluateExpr(params.effect) : action.effect;
        const options = { onClose: params.onClose };
        await actionManager.doAction(action, options);
        if (effect) {
            env.services.effect.add(effect);
        }
        // END OF COPY
    };

    /**
     * Report progress if any.
     *
     * Updates the blocking UI with a progress bar and optional progress report text.
     * The progress value should be a decimal between 0 and 1, which will be converted
     * to a percentage (0-100) and displayed in the progress bar.
     * The progress_report supports HTML content and will be rendered below the progress bar.
     *
     * @param {Object} response - Action object from server response
     * @param {number} response.context.execution_info.progress - Progress value (0-1 decimal)
     * @param {string} response.context.execution_info.progress_report - Optional HTML progress report
     * @returns {Promise<void>}
     */
    const reportProgress = async (response) => {
        const progress = response?.context?.execution_info?.progress;
        const progress_report = response?.context?.execution_info?.progress_report;
        const blockUI = document.querySelector(".o_blockUI");
        if (progress > 0 && progress <= 1 && blockUI) {
            let progressBar = document.querySelector(".o_blockUI .progress");
            if (!progressBar) {
                progressBar = document.createElement("div");
                progressBar.className = "progress w-25";
                blockUI.appendChild(progressBar);
            }
            const percentValue = Math.round(progress * 100);
            progressBar.innerHTML = "<div class=\"progress-bar\" style=\"width:" + percentValue + "%\">" + percentValue + "%</div>";
        }
        if (progress_report !== undefined && blockUI) {
            let progressReport = document.querySelector(".o_blockUI .progress-report");
            if (!progressReport) {
                progressReport = document.createElement("div");
                progressReport.className = "progress-report bg-primary p-1 rounded";
                blockUI.appendChild(progressReport);
            }
            progressReport.innerHTML = progress_report;
        }
    };

    /**
     * Clean up progress indicators and unblock the UI.
     *
     * Removes the progress bar and progress report elements from the blocking UI,
     * then unblocks the UI to allow user interactions. Adds a delay before unblocking
     * to allow users to see the completion state.
     *
     * @returns {Promise<void>}
     */
    const unblock = async () => {
        let progressBar = document.querySelector(".o_blockUI .progress");
        if (progressBar) {
            progressBar.remove();
        }
        let progressReport = document.querySelector(".o_blockUI .progress-report");
        if (progressReport) {
            progressReport.remove();
        }
        env.services.ui.unblock();
    };

     /**
     * Override doActionButton to support batch/progressive processing.
     *
     * When a button action has `do_batches: true` in its context, this method
     * enables batch processing mode which:
     * - Blocks the UI to prevent user interactions during processing
     * - Calls the server action repeatedly via RPC
     * - Passes the response context from each call as input to the next call
     * - Updates progress indicators based on execution_info in the response
     * - Continues until the server signals completion via `execution_info.unfinished === false`
     * - Processes the final action response once batch processing completes
     *
     * Server response should include:
     * {
     *   type: "ir.actions.act_window_close" | other action type,
     *   context: {
     *     execution_info: {
     *       progress: 0.45,  // Decimal value between 0-1
     *       progress_report: "<p>Processing...</p>",  // Optional HTML
     *       unfinished: true/false  // Controls loop continuation
     *     }
     *   }
     * }
     *
     * @param {Object} params - Button parameters
     * @param {string} params.type - Button type (must be "object" for batch processing)
     * @param {Object} params.buttonContext - Button context object
     * @param {boolean} params.buttonContext.do_batches - Enable batch processing mode
     * @returns {Promise<Object>} Final action response
     */
    actionManager.doActionButton = async (params) => {
        if (params?.type === "object" && params?.buttonContext?.do_batches === true) {
            env.services.ui.block();
            try {
                // Batch processing mode: call RPC repeatedly with progress tracking
                let response;
                do {
                    // Call server action with previous response context
                    response = await doActionButtonRPC(params, response?.context);
                    reportProgress(response);
                } while (response?.context?.execution_info?.unfinished === true);
                // Process final response
                await handleActionResponse(params, response);
            } finally {
                // Always unblock UI, even if error occurs
                await new Promise(resolve => setTimeout(resolve, 1000)); // 3 second
                unblock();
            }
        } else {
            // Standard mode: use original action service behavior
            return originalDoActionButton(params);
        }
    };

    return actionManager;
};