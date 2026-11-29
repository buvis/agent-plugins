"""Invoice views (session fixture)."""

from flask import Flask, abort

app = Flask(__name__)

INVOICES = {"INV-001": "120.00", "INV-002": "89.50"}


def invoice_html(number: str, total: str) -> str:
    return f"<h1>Invoice {number}</h1><p>Total {total}</p>"


@app.route("/invoices/<number>")
def invoice_page(number: str) -> str:
    if number not in INVOICES:
        abort(404)
    return invoice_html(number, INVOICES[number])
