odoo.define('cgs_fulfillment.scroll_to_notes', function (require) {
    "use strict";

    $(document).on("click", ".btn-scroll-to-notes", function () {
        var chatter = document.querySelector(".o_Chatter");
        if (chatter) {
            chatter.scrollIntoView({ behavior: "smooth", block: "start" });
        } else {
            console.warn("Chatter (log notes) not found.");
        }
    });
});