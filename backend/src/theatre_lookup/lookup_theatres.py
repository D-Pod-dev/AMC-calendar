import json
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.dom import minidom

# import requests
from rapidfuzz import fuzz

theatres_database = None
theatres_list = None

def print_xml(xml):
    if type(xml) == str:
        print(minidom.parseString(xml).toprettyxml(indent=" "*4))
    elif type(xml) == ET.Element:
        ET.dump(xml)
        # print(minidom.parseString(ET.tostring(xml, encoding="unicode")).toprettyxml(indent=" "*2))

def fetch_theatre_list():
    # global SITEMAP_THEATRES_XML, theatres_list
    
    # SITEMAP_THEATRES_XML = ET.fromstring(requests.get("https://www.amctheatres.com/sitemaps/sitemap-theatres.xml").text)
    # ET.indent(SITEMAP_THEATRES_XML, space=" "*2)

    # for e in SITEMAP_THEATRES_XML.iter():
    #     if "{" in e.tag:
    #         e.tag = e.tag.split("}", 1)[1]

    # theatres_list = [{"url": url[0].text, **{attr.get("name"): attr.text for attr in url.findall(".//Attribute")}} for url in SITEMAP_THEATRES_XML]

    global theatres_database, theatres_list

    json_path = Path(__file__).parent / "fandango_theatres.json"
    
    with open(json_path) as db:
        theatres_database = json.load(db)
        theatres_list = theatres_database["theatres"]

def lookup_theatres(query: str, search_by:str = "city", count: int = 10):
    # load theatres if not loaded yet
    if theatres_list is None:
        fetch_theatre_list()

    if search_by == "city":
        get_field = lambda t: t["address"]["addressLocality"]
    else:
        get_field = lambda t: t[search_by]

    matches = sorted(
        ({
            "ratio": fuzz.token_set_ratio(query.lower(),
            get_field(theatres_list[theatre_url]).lower()), 
            **theatres_list[theatre_url],
            "url": theatre_url
        } for theatre_url in theatres_list),

        key=lambda theatre: theatre["ratio"],
            reverse=True)

    return matches[:count]

def get_theatre(theatre_url):
    try:
        return {**theatres_list[theatre_url], "url": theatre_url}
    except KeyError:
        return None

if __name__ == "__main__":
    print(json.dumps(lookup_theatres("Seattle"), indent=4))