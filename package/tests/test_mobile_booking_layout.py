# SPDX-License-Identifier: GPL-2.0-only
# Copyright (C) 2026 René Fieler (RenFie)
"""Guard the compact mobile web-booking layout against future table-column changes."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class MobileBookingLayoutTests(unittest.TestCase):
    def test_independent_collapsed_cards_and_desktop_table(self):
        template = (ROOT / "templates" / "bookings.html").read_text(encoding="utf-8")
        css = (ROOT / "static" / "mobile.css").read_text(encoding="utf-8")
        self.assertIn('class="table-wrap mobile-web-booking-list web-bookings-desktop"', template)
        self.assertIn('class="web-bookings-compact"', template)
        self.assertIn('<details class="compact-booking{% if t.day > today %}', template)
        self.assertIn('<summary class="compact-booking-summary">', template)
        self.assertIn('category_names.get(t.category_id', template)
        self.assertIn('.web-bookings-desktop{display:none!important}', css)
        self.assertIn('.web-bookings-compact{display:grid;', css)
        self.assertIn(':is(#buchungen,.web-bookings-compact) .compact-booking-summary', css)
        self.assertIn('transfer-booking', template)
        self.assertIn('recurring-booking', template)
        self.assertIn('future-booking', template)
        self.assertIn('name="web-booking-details"', template)
        colors=(ROOT / 'static' / 'style.css').read_text(encoding='utf-8')
        self.assertIn(':is(#buchungen,.web-bookings-compact) .compact-booking.transfer-booking', colors)
        self.assertIn(':is(#buchungen,.web-bookings-compact) .compact-booking.recurring-booking', colors)
        self.assertIn(':is(#buchungen,.web-bookings-compact) .compact-booking.future-booking', colors)
        self.assertNotIn('<details class="compact-booking" open', template)

    def test_notes_are_visible_on_collapsed_mobile_cards(self):
        dashboard = (ROOT / 'templates' / 'dashboard.html').read_text(encoding='utf-8')
        bookings = (ROOT / 'templates' / 'bookings.html').read_text(encoding='utf-8')
        css = (ROOT / 'static' / 'mobile.css').read_text(encoding='utf-8')
        for template in (dashboard, bookings):
            # The note preview must be inside the summary, not just expanded details.
            start = template.index('<summary class="compact-booking-summary">')
            summary = template[start:template.index('</summary>', start)]
            self.assertIn('{% if t.note %}<span class="compact-booking-note-preview" title="{{ t.note }}">Notiz: {{ t.note }}</span>{% endif %}', summary)
            self.assertIn('class="compact-booking-note"', template)
            self.assertIn('class="compact-booking-amount', summary)
        self.assertIn(':is(#buchungen,.web-bookings-compact) .compact-booking-note-preview', css)
        self.assertIn('-webkit-line-clamp:2', css)

    def test_booking_type_and_recurring_badges_on_both_mobile_lists(self):
        dashboard = (ROOT / 'templates' / 'dashboard.html').read_text(encoding='utf-8')
        bookings = (ROOT / 'templates' / 'bookings.html').read_text(encoding='utf-8')
        mobile_css = (ROOT / 'static' / 'mobile.css').read_text(encoding='utf-8')
        desktop_css = (ROOT / 'static' / 'style.css').read_text(encoding='utf-8')
        for template in (dashboard, bookings):
            start = template.index('<summary class="compact-booking-summary">')
            summary = template[start:template.index('</summary>', start)]
            self.assertIn('class="compact-booking-badges"', summary)
            for css_class in ('booking-expense', 'booking-income', 'booking-neutral',
                              'recurring-booking-badge', 'rule-matched-badge'):
                self.assertIn(css_class, summary)
            self.assertIn('t.amount < 0', summary)
            self.assertIn('t.amount > 0', summary)
            self.assertIn('t.to_account_id', summary)
            self.assertIn('t.is_recurring', summary)
            self.assertIn('t.is_rule_matched', summary)
            self.assertIn('compact-booking-note-preview', summary)
        self.assertIn('.compact-booking-badges{display:flex;', mobile_css)
        self.assertIn('background:#f8f2de', desktop_css)
        self.assertIn('booking-type booking-expense', dashboard)
        self.assertIn('booking-type booking-expense', bookings)

    def test_desktop_action_buttons_share_dashboard_rules(self):
        booking = (ROOT / "templates" / "bookings.html").read_text(encoding="utf-8")
        dashboard = (ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        css = (ROOT / "static" / "style.css").read_text(encoding="utf-8")
        self.assertIn('class="finance-row-actions dashboard-row-actions"', booking)
        self.assertIn('class="finance-row-actions dashboard-row-actions"', dashboard)
        self.assertIn('<button class="secondary danger-action" type="submit">Löschen</button>', booking)
        self.assertIn(':is(#buchungen .dashboard-desktop-ledger,.web-bookings-desktop) td.dashboard-row-actions', css)
        self.assertIn('min-height:30px;padding:5px 7px;margin:0 2px;', css)

    def test_category_sorting_remains_available(self):
        template = (ROOT / "templates" / "bookings.html").read_text(encoding="utf-8")
        app = (ROOT / "src" / "app.py").read_text(encoding="utf-8")
        self.assertIn("('category','Kategorie')", template)
        self.assertIn("if sort_key == 'category':", app)

if __name__ == "__main__":
    unittest.main()
