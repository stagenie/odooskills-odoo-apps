import { registry } from "@web/core/registry";

registry.category("web_tour.tours").add("oski_announcement_banner", {
    url: "/odoo",
    steps: () => [
        { trigger: ".o_oski_announcement:contains('Tour banner')" },
        { trigger: ".o_oski_announcement .o_oski_announcement_close", run: "click" },
        { trigger: "body:not(:has(.o_oski_announcement))" },
        // Reload: the dismissal is kept in the browser, the banner stays hidden.
        { trigger: "body", expectUnloadPage: true, run() { window.location.reload(); } },
        { trigger: ".o_navbar" },
        { trigger: "body:not(:has(.o_oski_announcement))", run: () => new Promise((resolve) => setTimeout(resolve, 1000)) },
        { trigger: "body:not(:has(.o_oski_announcement))" },
    ],
});

registry.category("web_tour.tours").add("oski_announcement_banner_absent", {
    url: "/odoo",
    steps: () => [
        { trigger: ".o_navbar" },
        { trigger: "body:not(:has(.o_oski_announcement))" },
    ],
});
