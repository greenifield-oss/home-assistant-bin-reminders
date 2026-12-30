"""Guided setup and options flow using friendly local choices."""
from urllib.parse import urlparse
import json
from pathlib import Path
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector, entity_registry as er
from .const import DOMAIN, COLORS
from .model import parse_manual_dates
from .profiles import profile_for
from .setup_choices import official_lookup, suggested_calendar, friendly_phone, WCS, UKBCD

CATALOGUE=json.loads((Path(__file__).parent/"councils.json").read_text())["authorities"]
COUNCILS=[x["name"] for x in CATALOGUE]
PROVIDERS={"waste_collection_schedule","uk_bin_collection"}
RESIDENTS=("one","two","three")

def choose(options,multiple=False,custom=False):
    return selector.SelectSelector(selector.SelectSelectorConfig(options=options,multiple=multiple,custom_value=custom,mode=selector.SelectSelectorMode.DROPDOWN))

def option(value,label):
    return {"value":value,"label":label}

def fld(key, default=None, required=False):
    fn=vol.Required if required else vol.Optional
    return fn(key,default=default) if default not in (None,"") else fn(key)

def label(entity):
    return entity.attributes.get("friendly_name") or entity.entity_id

def calendar_options(hass,preferred=False):
    reg=er.async_get(hass)
    result={}
    for state in hass.states.async_all("calendar"):
        entry=reg.async_get(state.entity_id)
        if preferred and (not entry or entry.platform not in PROVIDERS):
            continue
        result[state.entity_id]=label(state)
    return dict(sorted(result.items(),key=lambda item:item[1].casefold()))

def mobile_options(hass):
    actions=hass.services.async_services().get("notify",{})
    return {name:friendly_phone(name) for name in sorted(actions) if name.startswith("mobile_app_")}

def person_options(hass):
    return {s.entity_id:label(s) for s in sorted(hass.states.async_all("person"),key=lambda s:label(s).casefold())}

def source_schema(values):
    return vol.Schema({
        fld("council_name",values.get("council_name"),True):choose(COUNCILS,custom=True),
        fld("source_mode",values.get("source_mode","automatic"),True):choose([option("automatic","Automatic · council collection calendars"),option("manual","Manual · enter collection dates")]),
    })

class Wizard:
    def initialise(self,initial):
        self.values=dict(initial)
        self._original=dict(initial)

    def link_context(self):
        council=self.values.get("council_name","")
        authority=next((x for x in CATALOGUE if x["name"].casefold()==council.casefold()),{})
        candidates=authority.get("schedule_provider_candidates",[])
        return {"council":council,"lookup":official_lookup(council),"wcs":WCS,"ukbcd":UKBCD,
                "candidate":", ".join(candidates) if candidates else "Search the provider for your council; availability varies."}

    async def source_step(self,step_id,user_input):
        errors={}
        if user_input is not None:
            council=user_input.get("council_name","").strip()
            if not council:
                errors["council_name"]="required"
            else:
                if council!=self.values.get("council_name"):
                    for key in ["enabled_bins","garden_colour","guide_url","manual_dates",*[f"calendar_{c}" for c in COLORS]]:
                        self.values.pop(key,None)
                self.values.update(user_input)
                self.values["council_name"]=council
                if self.values["source_mode"]=="automatic" and not calendar_options(self.hass,preferred=True):
                    return await self.async_step_provider()
                return await self.async_step_bins()
        return self.async_show_form(step_id=step_id,data_schema=source_schema(user_input or self.values),errors=errors)

    async def async_step_provider(self,user_input=None):
        errors={}
        choices=[option("retry","I've set up a council provider — check again"),option("manual","Enter collection dates manually instead")]
        if calendar_options(self.hass):
            choices.insert(1,option("existing","Use my existing Home Assistant calendars"))
        if user_input:
            action=user_input["provider_action"]
            if action=="manual":
                self.values["source_mode"]="manual"
                return await self.async_step_bins()
            if action=="existing" and calendar_options(self.hass):
                return await self.async_step_bins()
            if action=="retry" and calendar_options(self.hass,preferred=True):
                return await self.async_step_bins()
            errors["base"]="no_calendar"
        return self.async_show_form(step_id="provider",data_schema=vol.Schema({vol.Required("provider_action",default="retry"):choose(choices)}),description_placeholders=self.link_context(),errors=errors)

    async def async_step_bins(self,user_input=None):
        profile=profile_for(self.values.get("council_name",""))
        discovered=calendar_options(self.hass,preferred=True)
        defaults=list(profile.get("types",{})) or [c for c in COLORS if suggested_calendar(c,discovered)]
        values={**self.values,**(user_input or {})}
        errors={}
        if user_input is not None:
            enabled=user_input.get("enabled_bins",[])
            if not enabled:
                errors["enabled_bins"]="required"
            guide=user_input.get("guide_url","").strip()
            if guide and (urlparse(guide).scheme!="https" or not urlparse(guide).netloc):
                errors["guide_url"]="invalid_url"
            if not errors:
                self.values["enabled_bins"]=enabled
                self.values["guide_url"]=guide
                return await self.async_step_garden()
        schema=vol.Schema({
            fld("enabled_bins",values.get("enabled_bins",defaults),True):choose([option(c,c.title()) for c in COLORS],multiple=True),
            fld("guide_url",values.get("guide_url",profile.get("guide_url"))):selector.TextSelector(),
        })
        return self.async_show_form(step_id="bins",data_schema=schema,description_placeholders=self.link_context(),errors=errors)

    async def async_step_garden(self,user_input=None):
        enabled=self.values["enabled_bins"]
        profile=profile_for(self.values["council_name"])
        default=self.values.get("garden_colour",profile.get("garden","none"))
        if default not in enabled:default="none"
        if user_input is not None:
            self.values["garden_colour"]=user_input["garden_colour"]
            if self.values["source_mode"]=="automatic":
                return await self.async_step_calendars()
            return await self.async_step_manual()
        return self.async_show_form(step_id="garden",data_schema=vol.Schema({
            vol.Required("garden_colour",default=default):choose([option("none","No optional garden bin"),*[option(c,c.title()+" bin") for c in enabled]])
        }))

    async def async_step_calendars(self,user_input=None):
        all_calendars=calendar_options(self.hass)
        preferred=calendar_options(self.hass,preferred=True)
        candidates=preferred or all_calendars
        if not all_calendars:
            return await self.async_step_provider()
        enabled=self.values["enabled_bins"]
        errors={}
        if user_input is not None:
            ids=set()
            for c in enabled:
                k=f"calendar_{c}";e=user_input.get(k)
                if not e or e not in all_calendars or e in ids:errors[k]="invalid_calendar"
                ids.add(e)
            try:parse_manual_dates(user_input.get("manual_dates",""))
            except ValueError:errors["manual_dates"]="invalid_dates"
            if not errors:
                self.values["manual_dates"]=user_input.get("manual_dates","")
                for c in COLORS:self.values.pop("calendar_"+c,None)
                self.values.update({k:v for k,v in user_input.items() if k.startswith("calendar_")})
                return await self.async_step_reminders()
        schema={}
        # Existing settings stay selected; any calendar is selectable without internal IDs.
        labels=[option(e,n) for e,n in all_calendars.items()]
        for c in enabled:
            k=f"calendar_{c}";default=(user_input or {}).get(k,self.values.get(k)) or suggested_calendar(c,candidates)
            schema[fld(k,default if default in all_calendars else None,True)]=choose(labels)
        schema[fld("manual_dates",(user_input or self.values).get("manual_dates"))]=selector.TextSelector(selector.TextSelectorConfig(multiline=True))
        return self.async_show_form(step_id="calendars",data_schema=vol.Schema(schema),description_placeholders=self.link_context(),errors=errors)

    async def async_step_manual(self,user_input=None):
        errors={}
        if user_input is not None:
            try:
                data=parse_manual_dates(user_input["manual_dates"])
                if not any(data[c] for c in self.values["enabled_bins"]):
                    errors["manual_dates"]="missing_dates"
            except ValueError:errors["manual_dates"]="invalid_dates"
            if not errors:
                self.values["manual_dates"]=user_input["manual_dates"]
                return await self.async_step_reminders()
        return self.async_show_form(step_id="manual",data_schema=vol.Schema({
            fld("manual_dates",(user_input or self.values).get("manual_dates"),True):selector.TextSelector(selector.TextSelectorConfig(multiline=True))
        }),description_placeholders=self.link_context(),errors=errors)

    async def async_step_reminders(self,user_input=None):
        people=person_options(self.hass)
        phones=mobile_options(self.hass)
        max_count=min(len(people),len(phones),3)
        choices=[option("0","Dashboard only — no phone reminders")]+[option(str(n),f"{n} {'person' if n==1 else 'people'}") for n in range(1,max_count+1)]
        count=sum(bool(self.values.get("person_"+k)) for k in RESIDENTS)
        default=str(min(count or 1,max_count))
        if user_input is not None:
            self.count=int(user_input["resident_count"])
            if self.count==0:
                for key in RESIDENTS:
                    self.values.pop("person_"+key,None);self.values.pop("notify_"+key,None)
                return self.finish()
            return await self.async_step_residents()
        return self.async_show_form(step_id="reminders",data_schema=vol.Schema({
            vol.Required("resident_count",default=default):choose(choices)
        }),description_placeholders={"phone_count":str(len(phones)),"person_count":str(len(people))})

    async def async_step_residents(self,user_input=None):
        people=person_options(self.hass);phones=mobile_options(self.hass)
        errors={}
        if user_input is not None:
            used_p=set();used_n=set()
            for k in RESIDENTS[:self.count]:
                pk,nk="person_"+k,"notify_"+k;p,n=user_input.get(pk),user_input.get(nk)
                if p not in people or p in used_p:errors[pk]="invalid_person"
                if n not in phones or n in used_n:errors[nk]="invalid_notify"
                used_p.add(p);used_n.add(n)
            if not errors:
                for key in RESIDENTS:
                    self.values.pop("person_"+key,None);self.values.pop("notify_"+key,None)
                self.values.update(user_input)
                return self.finish()
        schema={}
        for k in RESIDENTS[:self.count]:
            pk,nk="person_"+k,"notify_"+k
            p=(user_input or self.values).get(pk)
            n=(user_input or self.values).get(nk,"").removeprefix("notify.")
            if self.count==1 and len(people)==1:p=next(iter(people))
            if self.count==1 and len(phones)==1:n=next(iter(phones))
            schema[fld(pk,p if p in people else None,True)]=choose([option(e,l) for e,l in people.items()])
            schema[fld(nk,n if n in phones else None,True)]=choose([option(e,l) for e,l in phones.items()])
        return self.async_show_form(step_id="residents",data_schema=vol.Schema(schema),errors=errors)

class BinRemindersConfigFlow(Wizard,config_entries.ConfigFlow,domain=DOMAIN):
    VERSION=1
    async def async_step_user(self,user_input=None):
        if self._async_current_entries():return self.async_abort(reason="already_configured")
        if not hasattr(self,"values"):self.initialise({})
        return await self.source_step("user",user_input)
    def finish(self):
        return self.async_create_entry(title="Bin Reminders",data=self.values)
    @staticmethod
    def async_get_options_flow(config_entry):
        return BinOptionsFlow()

class BinOptionsFlow(Wizard,config_entries.OptionsFlow):
    async def async_step_init(self,user_input=None):
        if not hasattr(self,"values"):
            self.initialise(self.config_entry.options or self.config_entry.data)
        return await self.source_step("init",user_input)
    def finish(self):
        return self.async_create_entry(title="",data=self.values)
