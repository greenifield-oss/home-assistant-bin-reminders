"""Verified council colour-to-waste mappings and guidance URLs.

Not a national exhaustive dataset. Other councils use explicitly configured
colours and the official guidance URL supplied by the household.
"""
PROFILES = {
    "stockport": {
        "guide_url": "https://www.stockport.gov.uk/what-you-can-put-in-your-bins",
        "garden": "green",
        "types": {"black":"general","blue":"paper","brown":"mixed","green":"organic"},
        "links": {"black":"https://www.stockport.gov.uk/what-you-can-put-in-your-bins/black-bin","blue":"https://www.stockport.gov.uk/what-you-can-put-in-your-bins/blue-bin-or-bag","brown":"https://www.stockport.gov.uk/what-you-can-put-in-your-bins/brown-bin-or-black-box","green":"https://www.stockport.gov.uk/what-you-can-put-in-your-bins/green-bin-and-food-waste-caddies"},
    },
    "manchester": {
        "guide_url": "https://www.manchester.gov.uk/bins-rubbish-and-recycling/blue-bins-bags-and-containers",
        "garden": "green",
        "types":{"grey":"general","black":"general","blue":"paper","brown":"mixed","green":"organic"},
        "links":{"grey":"https://www.manchester.gov.uk/bins-rubbish-and-recycling/blue-bins-bags-and-containers/greyblack-general-waste-bin","black":"https://www.manchester.gov.uk/bins-rubbish-and-recycling/blue-bins-bags-and-containers/greyblack-general-waste-bin","blue":"https://www.manchester.gov.uk/bins-rubbish-and-recycling/blue-bins-bags-and-containers","brown":"https://www.manchester.gov.uk/bins-rubbish-and-recycling/blue-bins-bags-and-containers/brown-bins-and-containers","green":"https://www.manchester.gov.uk/bins-rubbish-and-recycling/blue-bins-bags-and-containers/green-bins-containers-and-boxes"},
    },
    "bury": {
        "guide_url":"https://www.bury.gov.uk/waste-and-recycling/bins-information",
        "garden":"brown",
        "types":{"grey":"general","green":"paper","blue":"mixed","brown":"organic"},
        "links":{"grey":"https://www.bury.gov.uk/waste-and-recycling/bins-information","green":"https://www.bury.gov.uk/waste-and-recycling/bins-information/green-bin","blue":"https://www.bury.gov.uk/waste-and-recycling/bins-information/blue-bin","brown":"https://www.bury.gov.uk/waste-and-recycling/bins-information/brown-bin"},
    },
    "salford": {
        "guide_url":"https://www.salford.gov.uk/bins-and-recycling/recycling-bins-and-advice/",
        "garden":"pink",
        "types":{"black":"general","blue":"paper","brown":"mixed","pink":"organic"},
        "links":{},
    },
}

def profile_for(name: str) -> dict:
    clean=name.strip().lower().replace(" city council","").replace(" council","").replace(" metropolitan borough","")
    return PROFILES.get(clean,{})
