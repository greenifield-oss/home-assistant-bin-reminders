"""Tests for portable scheduling logic without Home Assistant installed."""
import importlib.util
from datetime import datetime
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location("bin_model",Path(__file__).resolve().parents[1]/"custom_components/bin_reminders/model.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class Tests(unittest.TestCase):
    def new(self):
        return {"target_date":"","due":[],"remaining":[],"missed":[],"closed_date":"","history":[]}
    def test_manual_multi_colour_and_holiday(self):
        p=m.parse_manual_dates("2027-01-06,blue,pink\n2027-01-09,grey\n2027-01-06,blue")
        self.assertEqual(p["blue"],["2027-01-06"])
        self.assertEqual(p["pink"],["2027-01-06"])
        self.assertEqual(p["grey"],["2027-01-09"])
        with self.assertRaises(ValueError):m.parse_manual_dates("2027-02-30,blue")
    def test_noon_gate_optional_garden_and_cutoff(self):
        p=m.parse_manual_dates("2027-01-06,blue,pink")
        s=self.new()
        self.assertFalse(m.prepare(s,datetime(2027,1,5,11,59),p,["blue","pink"]))
        self.assertTrue(m.prepare(s,datetime(2027,1,5,12),p,["blue"]))
        self.assertEqual(s["remaining"],["blue"])
        self.assertTrue(m.mark_out(s,datetime(2027,1,5,18),"blue"))
        self.assertFalse(m.prepare(s,datetime(2027,1,5,21),p,["blue"]))
        self.assertTrue(m.record_close(s,datetime(2027,1,6,5)))
        self.assertEqual(s["history"],[{"date":"2027-01-06","out":["blue"],"missed":[]}])
        self.assertFalse(m.record_close(s,datetime(2027,1,6,6)))
    def test_missed_past_deadline(self):
        s=self.new()
        p=m.parse_manual_dates("2027-01-06,black,blue")
        m.prepare(s,datetime(2027,1,5,12),p,["black","blue"])
        m.mark_out(s,datetime(2027,1,6,4,59),"black")
        self.assertFalse(m.mark_out(s,datetime(2027,1,6,5),"blue"))
        self.assertTrue(m.record_close(s,datetime(2027,1,6,8)))
        self.assertEqual(s["history"][0]["missed"],["blue"])
        self.assertEqual(s["remaining"],[])
    def test_later_feed_does_not_rearm_completed(self):
        s=self.new()
        p=m.parse_manual_dates("2027-01-06,blue")
        m.prepare(s,datetime(2027,1,5,12),p,["blue","brown"])
        m.mark_out(s,datetime(2027,1,5,13),"blue")
        p=m.parse_manual_dates("2027-01-06,blue,brown")
        self.assertTrue(m.prepare(s,datetime(2027,1,5,18),p,["blue","brown"]))
        self.assertEqual(s["remaining"],["brown"])

    def test_calendar_health_distinguishes_missing_and_distant(self):
        now=datetime(2027,1,5,12)
        health=m.calendar_health({"blue":["2027-01-06"],"brown":["2027-02-10"],"black":["2027-01-01"]},["blue","brown","black","pink"],["pink"],now)
        self.assertEqual(health,{"unavailable":["pink"],"no_future_dates":["black"],"beyond_21_days":["brown"]})

if __name__=="__main__":unittest.main()
