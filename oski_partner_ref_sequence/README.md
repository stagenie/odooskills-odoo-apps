# OdooSkills - Partner Code Sequence

Every new company or standalone contact gets an automatic code (`C00001`,
`C00002`, ...) in the standard **Reference** field of the partner.

## Behaviour

- Applies to companies and to contacts without a parent company. Contacts of a
  company (child contacts, addresses) get no code.
- A code typed by hand (or imported) is kept.
- Duplicating a partner gives the copy a new code.
- Works for every creation path: form, import, portal signup, quick create in a
  many2one field.
- Multi-company: if a sequence with code `oski.partner.ref` exists for the
  partner's company, it is used; otherwise the shared sequence.
- "Reference" column (hideable) next to the name in the contact list.
- List action **Assign Code** (contact managers only) gives a code to the selected
  records that have none.
- Search filter **Duplicate Code** lists partners whose code is shared with another
  partner the user can see (record rules apply: partners of companies the user
  cannot access are not counted); the Reference is also searchable from the search box.

## Limits

- Existing partners are not coded at install; select them in the list and use
  *Action > Assign Code*.
- The partner of every new user (employee or portal signup) also receives a code.
  The contact of a company you add in Settings > Companies (your own companies)
  gets no code.
- A contact that loses its parent later gets a code only through *Assign Code*.
- No code for child contacts: the code stays on the company. The standard invoice
  prints the customer code of the invoiced partner, so it shows only on invoices
  addressed to the company (or standalone contact) itself, not on those addressed
  to one of its contact persons or to a separate invoice address.
- Changing the prefix or padding of the sequence does not renumber existing codes.
- The sequence is a standard PostgreSQL sequence: a number drawn is never given
  back, so a failed save or the "Test" button of an import can leave gaps in the
  numbering.
- The duplicate filter compares exact codes (including archived partners); it
  does not block duplicates, it only shows them.
