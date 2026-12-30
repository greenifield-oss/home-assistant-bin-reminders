"""Bin Reminders local integration and sidebar panel."""
from pathlib import Path
import voluptuous as vol
from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.panel_custom import async_register_panel
from homeassistant.const import Platform
from .const import DOMAIN, COLORS, PANEL_PATH, VERSION
from .controller import BinController

PLATFORMS=[Platform.SENSOR]
async def async_setup(hass,config):
    domain=hass.data.setdefault(DOMAIN,{})
    if not domain.get("static"):
        directory=Path(__file__).parent/"frontend"
        await hass.http.async_register_static_paths([StaticPathConfig("/bin_reminders_frontend",str(directory),False)])
        domain["static"]=True
    return True

async def async_setup_entry(hass,entry):
    controller=BinController(hass,entry)
    entry.runtime_data=controller
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    await async_register_panel(hass,frontend_url_path=PANEL_PATH,webcomponent_name="bin-reminders-panel",
        sidebar_title="Bin Reminders",sidebar_icon="mdi:trash-can-outline",
        module_url="/bin_reminders_frontend/panel.js?v="+VERSION,require_admin=False)
    async def mark(call):
        await controller.async_mark(call.data["colour"])
    async def garden(call):
        await controller.async_set_garden(call.data["enabled"])
    hass.services.async_register(DOMAIN,"mark_out",mark,schema=vol.Schema({vol.Required("colour"):vol.In([*COLORS,"all"])}))
    hass.services.async_register(DOMAIN,"set_garden",garden,schema=vol.Schema({vol.Required("enabled"):bool}))
    entry.async_on_unload(entry.add_update_listener(_reload))
    await controller.start()
    return True

async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass,entry):
    if await hass.config_entries.async_unload_platforms(entry,PLATFORMS):
        await entry.runtime_data.stop()
        hass.services.async_remove(DOMAIN,"mark_out")
        hass.services.async_remove(DOMAIN,"set_garden")
        frontend.async_remove_panel(hass,PANEL_PATH)
        return True
    return False
