"""One state entity for the shared checklist and visual panel."""
from homeassistant.components.sensor import SensorEntity
from .const import DOMAIN

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BinStatus(entry.runtime_data,entry.entry_id)])

class BinStatus(SensorEntity):
    _attr_name="Bin Reminders status"
    _attr_should_poll=False
    _attr_icon="mdi:trash-can-outline"
    def __init__(self,controller, entry_id):
        self.controller=controller
        self._attr_unique_id=entry_id
    @property
    def native_value(self):
        return len(self.controller.state["remaining"])
    @property
    def extra_state_attributes(self):
        return self.controller.attributes()
    async def async_added_to_hass(self):
        self.async_on_remove(self.controller.add_listener(self.async_write_ha_state))
