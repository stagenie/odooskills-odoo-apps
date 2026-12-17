# Purchase Line Numbers

Numbers (1, 2, 3, ...) the product lines of every request for quotation and
purchase order, on screen and on both PDFs.

## Features

- Stored computed field `oski_line_number` on `purchase.order.line`.
- Sections, subsections and notes get 0 and are not numbered.
- Numbering follows the display order (`sequence`, then `id`) and updates when
  lines are reordered, added or removed.
- "No." column first in the lines table (read-only) and in the RFQ and PO PDFs.

## Configuration

None. Works as soon as it is installed.

## Limits

- Numbers are computed per order; lines are not numbered across several orders.
- Lines with a zero quantity are hidden by the standard PDFs but still counted,
  so the printed numbers can skip a value.
- Orders created before installation are numbered on the next change of their
  lines (the field is computed at install for existing lines).
- No renumbering mode (by section) and no custom number format.

## License

LGPL-3.
