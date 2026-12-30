const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
let Panel; class HTMLElement { attachShadow(){this.shadowRoot={innerHTML:'',querySelectorAll(){return []}};} }
const ctx={HTMLElement,customElements:{get:()=>null,define:(_,v)=>Panel=v},Intl,Date,console};
vm.createContext(ctx);vm.runInContext(fs.readFileSync('custom_components/bin_reminders/frontend/panel.js','utf8'),ctx);
const panel=new Panel();
const state={bin_reminders_marker:true,mode:'manual',council:'Example council',colours:['blue','pink'],enabled:['blue'],garden_colour:'pink',garden_enabled:false,timezone:'Europe/London',target_date:'',due:[],remaining:[],missed:[],closed_date:'',history:[],live:{},plan:{blue:['2099-01-01'],pink:['2099-01-01']},guide_url:'https://example.org/recycling',guide_profile:{types:{blue:'paper',pink:'organic'}}};
panel.hass={states:{'sensor.test':{attributes:state}},callService(){}};
assert.match(panel.shadowRoot.innerHTML,/Include Pink garden bin/);
assert.match(panel.shadowRoot.innerHTML,/Manual/);
assert.match(panel.shadowRoot.innerHTML,/days · Blue/);
state.calendar_health={no_future_dates:['blue']};panel.hass=panel.hass;assert.match(panel.shadowRoot.innerHTML,/No future dates: blue/);
assert.match(panel.shadowRoot.innerHTML,/What goes in blue bin/);
assert.doesNotMatch(panel.shadowRoot.innerHTML,/What goes in pink bin/);
panel.dialog='blue';panel.render();assert.match(panel.shadowRoot.innerHTML,/Newspapers/);assert.match(panel.shadowRoot.innerHTML,/https:\/\/example.org\/recycling/);
state.enabled=['blue','pink'];state.garden_enabled=true;panel.dialog=null;panel.hass=panel.hass;assert.match(panel.shadowRoot.innerHTML,/What goes in pink bin/);
console.log('PASS: manual dates, colour mapping, garden toggle, guide links');
