# SPDX-License-Identifier: GPL-2.0-only
# Copyright (C) 2026 René Fieler (RenFie)
"""Regression checks for instant searches and complete A5 print markup."""
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


class SearchAndA5Tests(unittest.TestCase):
    def test_dashboard_search_is_instant_and_server_complete(self):
        js = (BASE / "static/app.js").read_text(encoding="utf-8")
        html = (BASE / "templates/dashboard.html").read_text(encoding="utf-8")
        self.assertIn("previewQuick();", js)
        self.assertIn("pending = setTimeout(refreshQuick, 350);", js)
        self.assertIn("fetch(url.toString()", js)
        self.assertIn("new DOMParser().parseFromString", js)
        self.assertIn("replaceLedger(parsed);", js)
        self.assertIn("event.preventDefault();", js)
        self.assertIn("window.history.replaceState", js)
        self.assertIn("controller?.abort();", js)
        self.assertNotIn("quick.submit()", js)
        self.assertNotIn("setTimeout(submitQuick, 250)", js)
        self.assertNotIn("setTimeout(submitQuick, 4000)", js)
        self.assertIn('id="quick-filter-form"', html)
        self.assertIn('id="quick-filter-reset"', html)
        self.assertIn('id="quick-filter-status"', html)

    def test_booking_page_filters_mobile_and_desktop(self):
        js = (BASE / "static/app.js").read_text(encoding="utf-8")
        html = (BASE / "templates/bookings.html").read_text(encoding="utf-8")
        css = (BASE / "static/style.css").read_text(encoding="utf-8")
        for marker in ('id="booking-list-search"', 'id="booking-list-search-clear"',
                       'id="booking-list-search-count"', 'id="booking-list-search-empty"'):
            self.assertIn(marker, html)
        self.assertIn(".web-bookings-desktop tbody tr.mobile-booking-card", js)
        self.assertIn(".web-bookings-compact details.compact-booking", js)
        self.assertIn("input.addEventListener('input', apply)", js)
        self.assertIn(".web-bookings-compact details[hidden]", css)

    def test_print_keeps_all_content_and_hides_skip_link(self):
        js = (BASE / "static/app.js").read_text(encoding="utf-8")
        css = (BASE / "static/style.css").read_text(encoding="utf-8")
        html = (BASE / "templates/compact_report.html").read_text(encoding="utf-8")
        self.assertIn("@page compact_a5{size:A5 portrait;margin:6mm}", css)
        self.assertIn(".skip-to-content{display:none!important}", css)
        self.assertIn("zoom:var(--a5-fit-zoom,1)", css)
        self.assertIn("window.addEventListener('beforeprint', fitA5)", js)
        self.assertIn("sheet.getBoundingClientRect().height", js)
        self.assertNotIn("overflow:hidden!important", css.split("/* 1.9.67: A5 uses")[1])
        for marker in ("{% for t in incomes %}", "{% for group in groups %}",
                       "{% for t in group['items'] %}", 'class="compact-footer"'):
            self.assertIn(marker, html)


if __name__ == "__main__":
    unittest.main()
