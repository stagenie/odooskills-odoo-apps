# OdooSkills - Partner Documents

Keep the documents of each contact (company registration extract, insurance
certificate, tax certificate, professional license...) with their number,
issue and expiry dates and the files themselves, and get a reminder activity
before they expire.

## Use

- Menu *Contacts > Documents > Documents*: every document of your companies,
  with filters *Expiring*, *Expired*, *Valid*, *My Documents* and groupings
  *By Type*, *Contact*, *Validity*, *Responsible*. Expiring lines are orange,
  expired lines red.
- Contact form: smart button *Documents* with the number of active documents
  of the contact's commercial entity (the company and all its contacts); the
  button opens them and new documents default to the contact.
- Menu *Contacts > Documents > Document Types* (Contact managers): the types
  and their reminder delay (*Reminder Days*, 30 by default). Four types are
  created at installation and can be renamed, changed or archived; no legal
  type is imposed.

## Validity

Computed from the expiry date and the type's reminder days, with today's date
of the server (UTC):

| Validity | Rule |
|---|---|
| No Expiry | no expiry date |
| Expired | expiry date before today |
| Expiring Soon | today <= expiry date <= today + reminder days |
| Valid | later |

The validity is stored (so it can be filtered and grouped) and recomputed
every day by the scheduled action *Partner Documents: validity and
reminders*; changes are tracked in the chatter.

## Reminders

The same daily action plans one *Document Renewal* activity for each
expiring or expired document, due on the expiry date (today if already past).
It goes to the responsible user if he is active, allowed on the document's
company and can read the document; otherwise to the first active Contact
manager of that company; otherwise no activity is created and a warning is
logged (the job tries again the next day). Reminders are created without the
"activity assigned" email, so a first run over many documents does not send
one email per document.

- one reminder per document and expiry date: running the action twice, or
  marking the activity done, does not create another one;
- changing the expiry date (renewal) removes the open reminder; a new one is
  planned if the new date is again within the reminder delay;
- no reminder for archived documents or archived contacts;
- already expired documents are not recomputed by the daily job (an expired
  document stays expired until its expiry date changes, which recomputes it).

## Access

- Internal users: read every document of their companies; create, change
  and delete only the documents they are responsible for.
- Contact managers (*Contacts / Administrator*, `base.group_partner_manager`):
  every document of their companies, and the document types.
- Multi-company: a document belongs to one company (default: the current
  one) and is only visible in that company.
- Files: uploaded files are linked to the document (`res_model` / `res_id`),
  so reading them requires read access to the document. Portal users and
  users of other companies cannot read them.
- The form is read-only for users who are neither responsible nor Contact
  managers. A responsible user can hand a document over to another user, and
  then loses edit rights on it.
- The validity and the reminder marker are set by the system only: writing
  them from the client is refused.

## Limits

- No document upload or signature from the portal; suppliers cannot send
  their documents themselves.
- No legal check of the documents, no automatic renewal request by email to
  the contact (the reminder is an internal activity).
- One responsible user per document; without an eligible responsible user
  or Contact manager in the document's company, no reminder is created.
- "Today" is the server date (UTC): around midnight the validity can differ
  by one day from the user's time zone.
- Removing a file from a document does not delete the file; it stays linked
  to the document.
- Document versions and approval workflows are out of scope (see the QMS
  Documents suite).
- Uninstalling the module deletes all the documents and their attached
  files (standard Odoo behaviour on model removal): export them first.
