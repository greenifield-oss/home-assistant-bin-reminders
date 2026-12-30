"""Persistent collection checklist and presence-aware mobile notifications."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, time
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_change, async_track_time_interval, async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.exceptions import HomeAssistantError
from .const import DOMAIN, COLORS, PANEL_PATH, VERSION
from .model import parse_manual_dates, record_close, prepare, mark_out, calendar_health
from .profiles import profile_for

_LOGGER = logging.getLogger(__name__)
PALETTE = {
    "black":("#131313","#B7C0CC"),"blue":("#102A60","#60A5FA"),"brown":("#502B15","#D6A478"),
    "green":("#123B23","#86EFAC"),"grey":("#303940","#C6D0D9"),"pink":("#6A1843","#F9A8D4"),
    "red":("#711E20","#FCA5A5"),"yellow":("#5D4712","#FDE68A"),"purple":("#42266D","#C4B5FD"),
    "orange":("#713514","#FDBA74"),"white":("#3B424C","#FFFFFF"),
}

class BinController:
    def __init__(self, hass: HomeAssistant, entry):
        self.hass=hass
        self.entry=entry
        self.config=dict(entry.options) if entry.options else dict(entry.data)
        self.colours=[c for c in COLORS if c in self.config.get("enabled_bins", [])]
        self.garden=self.config.get("garden_colour","none")
        self.plan=parse_manual_dates(self.config.get("manual_dates",""))
        self.live={c:[] for c in COLORS}
        self.errors=[]
        self.health={}
        self.profile=profile_for(self.config.get("council_name",""))
        self.state={"target_date":"","due":[],"remaining":[],"missed":[],"closed_date":"","history":[],"garden_enabled":False}
        self.store=Store(hass,1,f"{DOMAIN}.{entry.entry_id}")
        self.lock=asyncio.Lock()
        self.listeners=[]
        self.unsub=[]
        self.sent=set()
        self.residents=[]
        for key in ("one","two","three"):
            p=self.config.get(f"person_{key}")
            n=self.config.get(f"notify_{key}","").removeprefix("notify.")
            if p and n.startswith("mobile_app_"):
                self.residents.append((p,n))

    @property
    def enabled(self):
        return [c for c in self.colours if c!=self.garden or self.state.get("garden_enabled",False)]

    def attributes(self):
        return {
            "version":VERSION,"bin_reminders_marker":True,"mode":self.config["source_mode"],"council":self.config.get("council_name",""),
            "guide_url":self.config.get("guide_url") or self.profile.get("guide_url") or "https://www.recyclenow.com/recycling-locator",
            "guide_profile":self.profile,"colours":self.colours,"enabled":self.enabled,"garden_colour":self.garden,
            "garden_enabled":self.state.get("garden_enabled",False),"target_date":self.state["target_date"],
            "due":self.state["due"],"remaining":self.state["remaining"],"missed":self.state["missed"],"closed_date":self.state["closed_date"],
            "history":self.state["history"][-104:],"live":self.live,"plan":self.plan,"errors":self.errors,"calendar_health":self.health,
            "timezone":self.hass.config.time_zone,
        }

    def add_listener(self, callback):
        self.listeners.append(callback)
        def remove():
            if callback in self.listeners:
                self.listeners.remove(callback)
        return remove

    def publish(self):
        for callback in list(self.listeners):
            callback()

    async def start(self):
        previous=await self.store.async_load()
        if isinstance(previous,dict):
            self.state.update(previous)
        self.unsub.append(async_track_time_change(self.hass,self._scheduled,hour=[5,12,18,21],minute=0,second=0))
        self.unsub.append(async_track_time_change(self.hass,self._fallback,hour=20,minute=15,second=0))
        self.unsub.append(async_track_time_interval(self.hass,self._periodic,timedelta(minutes=30)))
        self.unsub.append(async_track_state_change_event(self.hass,[p for p,_ in self.residents],self._presence))
        self.unsub.append(self.hass.bus.async_listen("mobile_app_notification_action",self._action))
        await self.refresh(force_notify=True)

    async def stop(self):
        for fn in self.unsub:
            fn()
        self.unsub.clear()
        await self.store.async_save(self.state)
        # Clearing only this integration’s tags avoids stale notifications on unload.
        for service,c in self.sent:
            for tag in (f"bin-reminders-{c}", f"bin-reminders-{c}-fallback"):
                try:
                    await self.hass.services.async_call("notify",service,{"message":"clear_notification","data":{"tag":tag}},blocking=True)
                except Exception:
                    _LOGGER.warning("Could not clear a bin reminder during unload")

    async def _scheduled(self, _now):
        await self.refresh(force_notify=True)

    async def _periodic(self, _now):
        await self.refresh()

    async def _fallback(self, _now):
        await self.refresh(fallback=True)

    async def _presence(self, event):
        old=event.data.get("old_state")
        new=event.data.get("new_state")
        if old and new and old.state==new.state:
            return
        async with self.lock:
            await self.sync_notifications(force=False)

    async def _action(self,event):
        action=event.data.get("action","")
        for c in COLORS:
            if action==f"BIN_REMINDERS_{c.upper()}_{self.state['target_date']}":
                await self.async_mark(c)
                return

    async def get_live(self):
        self.errors=[]
        latest={c:[] for c in COLORS}
        now=dt_util.now()
        start=(now-timedelta(days=1)).isoformat()
        end=(now+timedelta(days=730)).isoformat()
        async def fetch(c):
            ent=self.config.get(f"calendar_{c}")
            if not ent or c not in self.enabled:
                return
            state=self.hass.states.get(ent)
            if not state or state.state in ("unknown","unavailable"):
                self.errors.append(c)
                return
            try:
                r=await self.hass.services.async_call("calendar","get_events",{"entity_id":ent,"start_date_time":start,"end_date_time":end},blocking=True,return_response=True)
                for e in (r or {}).get(ent,{}).get("events",[]):
                    raw=e.get("start","")
                    if isinstance(raw,dict):
                        raw=raw.get("date") or raw.get("dateTime") or ""
                    if isinstance(raw,str) and len(raw)>=10:
                        datetime.fromisoformat(raw[:10])
                        latest[c].append(raw[:10])
                latest[c]=sorted(set(latest[c]))
            except Exception as err:
                self.errors.append(c)
                _LOGGER.warning("Unable to read the %s bin calendar: %s",c,type(err).__name__)
        await asyncio.gather(*(fetch(c) for c in self.enabled))
        self.live=latest

    async def refresh(self, force_notify=False, fallback=False):
        async with self.lock:
            now=dt_util.now()
            changed=record_close(self.state,now)
            if self.config["source_mode"]=="automatic":
                await self.get_live()
                source=self.live
            else:
                source=self.plan
                self.errors=[]
            self.health=calendar_health(source,self.enabled,self.errors,now)
            changed=prepare(self.state,now,source,self.enabled) or changed
            if changed:
                await self.store.async_save(self.state)
            self.publish()
            await self.sync_notifications(force=force_notify or changed or fallback,fallback=fallback)

    async def async_mark(self,colour):
        async with self.lock:
            now=dt_util.now()
            if mark_out(self.state,now,colour):
                await self.store.async_save(self.state)
                self.publish()
                await self.sync_notifications()

    async def async_set_garden(self, enabled):
        async with self.lock:
            if self.garden not in self.colours:
                raise HomeAssistantError("This household has no optional garden bin.")
            if self.state["remaining"]:
                raise HomeAssistantError("Change included bins after the current collection task ends.")
            self.state["garden_enabled"]=bool(enabled)
            await self.store.async_save(self.state)
            self.publish()
        await self.refresh()

    async def sync_notifications(self,force=False,fallback=False):
        now=dt_util.now()
        # Clear stale tasks at the deadline, even on presence-triggered refreshes.
        if record_close(self.state,now):
            await self.store.async_save(self.state)
            self.publish()
            force=True
        desired=set()
        for person,service in self.residents:
            s=self.hass.states.get(person)
            if s and s.state=="home":
                for c in self.state["remaining"]:
                    if c in self.enabled:
                        desired.add((service,c))
        current={(service,c) for _,service in self.residents for c in self.colours}
        to_clear=(current-desired if force else self.sent-desired)
        async def send(service,c,clear=False):
            tag=f"bin-reminders-{c}"
            try:
                if clear:
                    for t in (tag,tag+"-fallback"):
                        await self.hass.services.async_call("notify",service,{"message":"clear_notification","data":{"tag":t}},blocking=True)
                    return True
                bg,fg=PALETTE[c]
                await self.hass.services.async_call("notify",service,{"title":f"{c.title()} bin due out","message":"Is it out? Tap to mark done.","data":{"tag":tag,"live_update":True,"notification_icon":"mdi:trash-can","notification_icon_color":fg,"color":fg,"background_color":bg,"text_color":"#FFFFFF","critical_text":c.title()+" bin","url":"/"+PANEL_PATH,"alert_once":True}},blocking=True)
                if fallback or now.hour>=20 or now.hour<5:
                    await self.hass.services.async_call("notify",service,{"title":f"{c.title()} bin due out","message":"Is it out?","data":{"tag":tag+"-fallback","url":"/"+PANEL_PATH,"actions":[{"action":f"BIN_REMINDERS_{c.upper()}_{self.state['target_date']}","title":"Mark out"}]}},blocking=True)
                return True
            except Exception as err:
                _LOGGER.warning("A configured phone notification failed: %s",type(err).__name__)
                return False
        clearing=list(to_clear)
        sending=list(desired if force else desired-self.sent)
        outcomes=await asyncio.gather(*(send(s,c,True) for s,c in clearing),*(send(s,c) for s,c in sending))
        self.sent.difference_update(k for k,ok in zip(clearing,outcomes[:len(clearing)]) if ok)
        self.sent.update(k for k,ok in zip(sending,outcomes[len(clearing):]) if ok)
