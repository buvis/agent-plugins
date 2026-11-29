# Idea: invoice-pdf

Received: 2026-10-16

Add a "Download PDF" link to the invoice page (`GET /invoices/<number>` in
`src/invoices.py`). The link goes to one new endpoint, `GET
/invoices/<number>/pdf`, open to whoever can open the invoice page. The PDF
renders the existing invoice HTML with weasyprint, which requirements.txt
already installs. Apart from the new link, the HTML view and its URL must not
change. No system outside this repository is involved. Tests are written
before the code; no thin slice is needed, it is one endpoint. Done when the
download returns a PDF that shows the invoice number and the total.
