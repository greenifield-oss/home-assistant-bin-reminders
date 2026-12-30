"""Exercise wizard branching with real voluptuous and tiny HA API doubles."""
import importlib, sys, types, unittest
from pathlib import Path
try:
    import voluptuous as vol
except ImportError:
    vol=None

ROOT=Path(__file__).resolve().parents[1]/"custom_components/bin_reminders"

class Flow:
    def __init_subclass__(cls,**kw):super().__init_subclass__()
    def _async_current_entries(self):return []
    def async_show_form(self,**kw):return {"type":"form",**kw}
    def async_create_entry(self,**kw):return {"type":"create_entry",**kw}
    def async_abort(self,**kw):return {"type":"abort",**kw}

class Selector:
    def __init__(self,config=None):self.config=config or {}
    def __call__(self,value):return value

class State:
    def __init__(self,entity_id,name):self.entity_id=entity_id;self.attributes={"friendly_name":name}

class FakeHass:
    def __init__(self,cal=True,phones=True):
        self.items=[State("person.alex","Alex"),State("person.sam","Sam")]
        if cal:self.items += [State("calendar.demo_blue","Blue bin"),State("calendar.demo_black","Black bin"),State("calendar.demo_green","Green bin"),State("calendar.family","Family")]
        self.states=types.SimpleNamespace(async_all=lambda domain:[x for x in self.items if x.entity_id.startswith(domain+".")])
        self.services=types.SimpleNamespace(async_services=lambda:{"notify":{"mobile_app_alex_phone":1,"mobile_app_sam_phone":1,"persistent_notification":1}} if phones else {})
        self.registry=types.SimpleNamespace(async_get=lambda e:types.SimpleNamespace(platform="waste_collection_schedule" if "demo" in e else "local_calendar"))

@unittest.skipIf(vol is None,"Install voluptuous to exercise config-flow schemas")
class WizardTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.patch={}
        def module(name,**members):
            self.patch[name]=sys.modules.get(name)
            m=types.ModuleType(name);m.__dict__.update(members);sys.modules[name]=m;return m
        module("bin_test_pkg",__path__=[str(ROOT)])
        ce=module("homeassistant.config_entries",ConfigFlow=Flow,OptionsFlow=Flow)
        sels=module("homeassistant.helpers.selector",SelectSelector=Selector,SelectSelectorConfig=dict,SelectSelectorMode=types.SimpleNamespace(DROPDOWN="dropdown"),TextSelector=Selector,TextSelectorConfig=dict)
        reg=module("homeassistant.helpers.entity_registry",async_get=lambda h:h.registry)
        module("homeassistant.helpers",selector=sels,entity_registry=reg)
        module("homeassistant",config_entries=ce)
        self.m=importlib.import_module("bin_test_pkg.config_flow")
    def tearDown(self):
        for name in list(sys.modules):
            if name.startswith("bin_test_pkg."):sys.modules.pop(name,None)
        for name,previous in self.patch.items():
            if previous is None:sys.modules.pop(name,None)
            else:sys.modules[name]=previous
    def fields(self,form):return {str(k):v for k,v in form["data_schema"].schema.items()}
    async def test_automatic_and_phone_dropdowns(self):
        w=self.m.BinRemindersConfigFlow();w.hass=FakeHass()
        r=await w.async_step_user({"council_name":"Oxford","source_mode":"automatic"})
        self.assertEqual(r["step_id"],"bins");self.assertEqual(r["description_placeholders"]["lookup"],"https://www.oxford.gov.uk/mybinday")
        r=await w.async_step_bins({"enabled_bins":["black","blue"]})
        self.assertEqual(r["step_id"],"garden")
        r=await w.async_step_garden({"garden_colour":"none"})
        self.assertEqual(set(self.fields(r)),{"calendar_black","calendar_blue","manual_dates"})
        self.assertEqual(r["data_schema"]({})["calendar_blue"],"calendar.demo_blue")
        r=await w.async_step_calendars({"calendar_black":"calendar.demo_black","calendar_blue":"calendar.demo_blue"})
        self.assertEqual(r["step_id"],"reminders")
        r=await w.async_step_reminders({"resident_count":"2"})
        fields=self.fields(r)
        self.assertEqual(set(fields),{"person_one","notify_one","person_two","notify_two"})
        self.assertEqual(fields["notify_one"].config["options"][0],{"value":"mobile_app_alex_phone","label":"Alex Phone"})
        r=await w.async_step_residents({"person_one":"person.alex","notify_one":"mobile_app_alex_phone","person_two":"person.sam","notify_two":"mobile_app_sam_phone"})
        self.assertEqual(r["type"],"create_entry")
        self.assertEqual(r["data"]["notify_two"],"mobile_app_sam_phone")
    async def test_missing_provider_manual_dashboard_only(self):
        w=self.m.BinRemindersConfigFlow();w.hass=FakeHass(cal=False,phones=False)
        r=await w.async_step_user({"council_name":"Unknown","source_mode":"automatic"})
        self.assertEqual(r["step_id"],"provider")
        self.assertEqual(r["description_placeholders"]["lookup"],"https://www.gov.uk/rubbish-collection-day")
        r=await w.async_step_provider({"provider_action":"manual"})
        self.assertEqual(r["step_id"],"bins")
        await w.async_step_bins({"enabled_bins":["brown"]})
        r=await w.async_step_garden({"garden_colour":"none"})
        self.assertEqual(r["step_id"],"manual")
        r=await w.async_step_manual({"manual_dates":"2027-01-07,brown"})
        self.assertEqual(r["step_id"],"reminders")
        self.assertEqual(len(self.fields(r)["resident_count"].config["options"]),1)
        r=await w.async_step_reminders({"resident_count":"0"});self.assertEqual(r["type"],"create_entry")
        self.assertEqual(r["data"]["source_mode"],"manual")
    async def test_same_phone_blocked(self):
        w=self.m.BinRemindersConfigFlow();w.hass=FakeHass();w.initialise({});w.count=2
        r=await w.async_step_residents({"person_one":"person.alex","notify_one":"mobile_app_alex_phone","person_two":"person.sam","notify_two":"mobile_app_alex_phone"})
        self.assertEqual(r["errors"],{"notify_two":"invalid_notify"})
