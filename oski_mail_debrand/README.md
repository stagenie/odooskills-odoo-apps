# Mail Debranding (oski_mail_debrand)

Removes "Powered by Odoo" from the standard email layouts
(`mail.mail_notification_layout`, `mail.mail_notification_light`) and from the
portal / frontend footer, per company (Settings > General Settings > Mail
Debranding). Enabled by default; untick to restore the original display.

## Limits

- Only the "Powered by Odoo" mention is removed. The company name, contact
  details and the unfollow link stay.
- The login page footer is not touched (see Login Page Branding).
- Layouts added by other modules, or custom email templates that carry their own
  mention, are not modified.
- The Odoo brand stays visible elsewhere (About dialog, database manager...).
- Other core "Powered by Odoo" spots are not covered: the signup email
  (`auth_signup` templates), digest emails, the survey pages, the Point of
  Sale receipt and customer display, Live Chat (transcript email and chat
  page), and the eLearning (`website_slides`), Gamification, Expenses and
  Lunch emails.
- Other debranding modules that rewrite the same core `t-if` conflict with
  this one: the module loaded last wins.
- Portal and website pages follow the flag of the visitor's / website's company;
  emails follow the flag of the document's company.
- With the flag on, the original unfollow footer block is kept but not shown:
  edits made to it by third-party modules have no effect while the flag is on.
