"""UI configuration and later source editing."""
from urllib.parse import urlparse
import json
from pathlib import Path
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from .const import DOMAIN, COLORS
from .model import parse_manual_dates

COUNCILS=[x["name"] for x in json.loads((Path(__file__).parent/"councils.json").read_text())["authorities"]]

def form_schema(values):
    def opt(k, default=None):
        value = values.get(k, default)
        return vol.Optional(k, default=value) if value not in (None, "") else vol.Optional(k)
    items = {
        vol.Required("source_mode", default=values.get("source_mode","automatic")): vol.In(["automatic","manual"]),
        vol.Required("council_name", default=values.get("council_name","Stockport")): selector.SelectSelector(selector.SelectSelectorConfig(options=COUNCILS,custom_value=True)),
        opt("guide_url"): str,
        vol.Required("enabled_bins", default=values.get("enabled_bins", ["black","blue","brown","green"])): selector.SelectSelector(selector.SelectSelectorConfig(options=list(COLORS), multiple=True)),
        vol.Required("garden_colour", default=values.get("garden_colour","green")): vol.In(["none", *COLORS]),
        opt("manual_dates"): selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
        opt("person_one"): selector.EntitySelector(selector.EntitySelectorConfig(domain="person")),
        opt("notify_one"): str,
        opt("person_two"): selector.EntitySelector(selector.EntitySelectorConfig(domain="person")),
        opt("notify_two"): str,
        opt("person_three"): selector.EntitySelector(selector.EntitySelectorConfig(domain="person")),
        opt("notify_three"): str,
    }
    for c in COLORS:
        key = f"calendar_{c}"
        items[opt(key)] = selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar"))
    return vol.Schema(items)

def validate(hass, data):
    errors = {}
    try:
        manual = parse_manual_dates(data.get("manual_dates", ""))
    except ValueError:
        errors["manual_dates"] = "invalid_dates"
        manual = {}
    if data.get("source_mode") == "manual" and not any(manual.values()):
        errors["manual_dates"] = "missing_dates"
    if not data.get("council_name","").strip():
        errors["council_name"] = "required"
    if data.get("guide_url"):
        u = urlparse(data["guide_url"])
        if u.scheme != "https" or not u.netloc:
            errors["guide_url"] = "invalid_url"
    enabled = data.get("enabled_bins", [])
    if not enabled or any(c not in COLORS for c in enabled):
        errors["enabled_bins"]="required"
    if data.get("garden_colour") not in ("none", *enabled):
        errors["garden_colour"]="invalid_garden"
    ids=[]
    if data.get("source_mode") == "automatic":
        for c in COLORS:
            key=f"calendar_{c}"
            entity=data.get(key)
            if c in enabled and not entity:
                errors[key]="required"
            if entity:
                if not entity.startswith("calendar.") or entity in ids or hass.states.get(entity) is None:
                    errors[key]="invalid_calendar"
                ids.append(entity)
    people, services = set(), set()
    for prefix in ("one","two","three"):
        pk,nk=f"person_{prefix}",f"notify_{prefix}"
        p,n=data.get(pk),data.get(nk)
        if not p and not n:
            continue
        if not p or not p.startswith("person.") or p in people or hass.states.get(p) is None:
            errors[pk]="invalid_person"
        service=(n or "").removeprefix("notify.")
        if not service.startswith("mobile_app_") or service in services or not hass.services.has_service("notify",service):
            errors[nk]="invalid_notify"
        people.add(p);services.add(service)
    if not people:
        errors["person_one"]="required"
    return errors

class BinRemindersConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION=1
    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")
        errors={}
        if user_input is not None:
            errors=validate(self.hass,user_input)
            if not errors:
                return self.async_create_entry(title="Bin Reminders",data=user_input)
        return self.async_show_form(step_id="user",data_schema=form_schema(user_input or {}),errors=errors)

    @staticmethod
    def async_get_options_flow(config_entry):
        return BinOptionsFlow()

class BinOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        values=dict(self.config_entry.options) if self.config_entry.options else dict(self.config_entry.data)
        errors={}
        if user_input is not None:
            errors=validate(self.hass,user_input)
            if not errors:
                return self.async_create_entry(title="",data=user_input)
            values=user_input
        return self.async_show_form(step_id="init",data_schema=form_schema(values),errors=errors)
