# Amount in Words (oski_amount_in_words)

Prints the document total in words (core `amount_to_text`, i.e. num2words) under the totals of customer invoices.
Setting: Settings > Invoicing > Customer Invoices > Amount in Words (per company): document language, or document language + Arabic.
Glue modules `oski_amount_in_words_sale` and `oski_amount_in_words_purchase` auto-install and add the line to quotations / sales orders and purchase orders.
An unsupported language or a currency without unit labels prints nothing.
