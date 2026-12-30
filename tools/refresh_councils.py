"""Refresh public ONS names/codes and WCS UK provider catalogue; no household data."""
import argparse, json, re, urllib.request, urllib.parse
from datetime import date
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ONS_DEFAULT="https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/LAD_DEC_2026_UK_NC/FeatureServer/0"
WCS="https://raw.githubusercontent.com/mampfes/hacs_waste_collection_schedule/master/info.md"

def fetch(url):
    with urllib.request.urlopen(url,timeout=35) as response:
        return response.read().decode("utf-8")

def normal(s):
    s=s.casefold().replace("&"," and ")
    s=re.sub(r"\b(london borough of|borough of|city of)\b"," ",s)
    s=re.sub(r"\b(metropolitan borough|district|borough|city|county|council|unitary)\b"," ",s)
    return " ".join(re.sub(r"[^\w ]"," ",s).split())

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--ons-layer",default=ONS_DEFAULT,help="ONS LAD names/codes ArcGIS table URL; update for new ONS editions")
    ap.add_argument("--ons-json",type=Path)
    ap.add_argument("--wcs-markdown",type=Path)
    args=ap.parse_args()
    if args.ons_json:
        data=json.loads(args.ons_json.read_text())
    else:
        meta=json.loads(fetch(args.ons_layer+"?f=json"))
        names=[f["name"] for f in meta.get("fields",[])]
        code=next(x for x in names if re.fullmatch(r"LAD\d\dCD",x))
        name=next(x for x in names if re.fullmatch(r"LAD\d\dNM",x))
        query=urllib.parse.urlencode({"where":"1=1","outFields":code+","+name,"returnGeometry":"false","f":"json","resultRecordCount":"1000"})
        data=json.loads(fetch(args.ons_layer+"/query?"+query))
    fs=data.get("features",[])
    if not fs or data.get("exceededTransferLimit"):
        raise RuntimeError("Unexpected empty or truncated ONS results")
    attrs=fs[0]["attributes"];code=next(k for k in attrs if re.fullmatch(r"LAD\d\dCD",k));name=next(k for k in attrs if re.fullmatch(r"LAD\d\dNM",k))
    md=args.wcs_markdown.read_text() if args.wcs_markdown else fetch(WCS)
    row=next(line for line in md.splitlines() if line.strip().startswith("| United Kingdom |"))
    providers=sorted(set(x.strip() for x in row.split("|")[2].split(",") if x.strip()),key=str.casefold)
    if len(providers)<150 or len(fs)<300:
        raise RuntimeError("Unexpectedly small catalogue; keep last known good file")
    lookup={}
    for provider in providers:
        lookup.setdefault(normal(provider),[]).append(provider)
    rows=[]
    for feature in fs:
        a=feature["attributes"]
        rows.append({"code":a[code],"name":a[name],"schedule_provider_candidates":lookup.get(normal(a[name]),[])})
    rows.sort(key=lambda x:x["name"].casefold())
    result={"sources":{"authority_names":"ONS Local Authority Districts names and codes; Open Government Licence v3.0 unless otherwise stated","ons_layer":args.ons_layer,"provider_directory":"Waste Collection Schedule UK provider listing","provider_url":WCS},"authorities":rows,"providers":providers}
    dest=ROOT/"custom_components/bin_reminders/councils.json"
    dest.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(f"{len(rows)} authority areas; {len(providers)} provider names; {sum(bool(r['schedule_provider_candidates']) for r in rows)} exact-normalisation provider candidates")
if __name__=="__main__":
    main()
