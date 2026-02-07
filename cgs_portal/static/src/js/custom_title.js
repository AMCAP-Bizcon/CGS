/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { WebClient } from "@web/webclient/webclient";

patch(WebClient.prototype, "custom_title_patch", {
    setup() {
        this._super();
        const brandName = "Galaxy RA"; // Custom brand name
        // Function to replace "Odoo" with "Galaxy RA"
        const modifyTitle = () => {
            if (document.title.includes("Odoo")) {
                document.title = document.title.replace(/\bOdoo\b/g, brandName);
            }
        };
        // Observe title changes dynamically
        const observer = new MutationObserver(() => {
            // If title contains "Odoo", modify it
            if (document.title.includes("Odoo")) {
                modifyTitle();
            }
        });
        // Observe changes to the <title> element
        observer.observe(document.querySelector("title"), { childList: true });
        // Just in case, apply the title modification after the script is loaded
        modifyTitle();
    },
});
