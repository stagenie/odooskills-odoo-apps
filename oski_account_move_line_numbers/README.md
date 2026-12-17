# Invoice Line Numbers

Numbers (1, 2, 3, ...) the product lines of customer invoices, credit notes and
vendor bills, on screen and on the PDF (with and without payments).

## Features

- Non-stored computed field `oski_line_number` on `account.move.line`.
- Sections, subsections, notes and technical lines (taxes, payment terms) get 0.
- Numbering follows the display order (`sequence`, then `id`) and updates as soon
  as lines are reordered, added or removed, including on unsaved lines.
- "No." column first in the invoice lines table (read-only) and at the start of
  the invoice PDF; section and note rows get an empty cell so columns stay aligned.

## Configuration

None. Works as soon as it is installed.

## Limits

- Numbers are computed per invoice; lines are not numbered across invoices.
- The number is not stored: it cannot be used in filters, groupings or exports of
  journal items.
- Collapsed sections: every product line is counted, even when the section
  hides its composition or prices. With *Hide Composition*, the lines of the
  section are not printed; with *Hide Prices*, they are printed without a number
  (empty No. cell). Either way the printed numbers can skip values. This is the
  same behaviour as the sale and purchase line number modules.
- Only invoices, credit notes and receipts are numbered, not journal entries.
- Localisation-specific invoice layouts that copy the standard template (some
  l10n_* modules) do not show the column.
- No renumbering by section and no custom number format.

## License

LGPL-3.
