"""Source-neutral setup choices. No household information leaves Home Assistant."""
import re

# Specific official lookups; every other authority gets the national postcode lookup.
COLLECTION_URLS = {
    "oxford": "https://www.oxford.gov.uk/mybinday",
    "stockport": "https://myaccount.stockport.gov.uk/address-finder/bin-collection",
}
NATIONAL_LOOKUP = "https://www.gov.uk/rubbish-collection-day"
WCS = "https://my.home-assistant.io/redirect/marketplace_repository/?owner=mampfes&repository=hacs_waste_collection_schedule&category=integration"
UKBCD = "https://my.home-assistant.io/redirect/marketplace_repository/?owner=robbrad&repository=UKBinCollectionData&category=integration"

def official_lookup(council):
    return COLLECTION_URLS.get(council.strip().lower(), NATIONAL_LOOKUP)

def words(value):
    return set(re.findall(r"[a-z0-9]+", value.casefold()))

def suggested_calendar(colour, candidates):
    """Prefill only a unique explicit colour match, never guess a waste type."""
    matches = [entity for entity, label in candidates.items() if colour in words(entity+" "+label)]
    return matches[0] if len(matches)==1 else None

def friendly_phone(action):
    return action.removeprefix("notify.").removeprefix("mobile_app_").replace("_"," ").title()
