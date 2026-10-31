"""Compatibility import for tax Q&A nodes."""

from app._compat import redirect

redirect(__name__, "app.modules.tax_qa.workflows.nodes")
