/** @odoo-module **/

import { registry } from "@web/core/registry";

/** Saisie décimale au clavier : « 2,5 » (virgule) doit compter 2,5 et non 2. */
function typeQty(text) {
    const input = document.querySelector(".o_barcode_table .o_qty_input");
    input.value = text;
    input.dispatchEvent(new Event("change", { bubbles: true }));
}

registry.category("web_tour.tours").add("oski_stock_barcode_decimal_tour", {
    steps: () => [
        {
            content: "Accueil : tuile Expédition",
            trigger: ".o_barcode_card:contains(DELIVERY)",
            run: "click",
        },
        {
            content: "Choisir le bon au kilo",
            trigger: ".o_picking_card:contains(OSKI-DEC)",
            run: "click",
        },
        {
            content: "Saisir 2,5 avec une virgule",
            trigger: ".o_barcode_list_count:contains(Total: 0/2.5)",
            run: () => typeQty("2,5"),
        },
        {
            content: "2,5 compté, pas 2",
            trigger: ".o_barcode_list_count:contains(Total: 2.5/2.5)",
        },
        {
            content: "Ligne complète",
            trigger: ".o_barcode_table tr.o_line_complete:contains(Article au kilo)",
        },
        {
            content: "Valider la livraison",
            trigger: ".o_barcode_btn.o_btn_primary:contains(Validate Delivery):enabled",
            run: "click",
        },
        {
            content: "Livraison validée",
            trigger: ".o_barcode_validated:contains(Delivery validated)",
        },
    ],
});
