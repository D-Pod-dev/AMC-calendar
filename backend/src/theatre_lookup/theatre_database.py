import json
import xml.etree.ElementTree as ET
from datetime import UTC
from datetime import datetime as dt
from pathlib import Path

import requests
from lookup_theatres import print_xml

TIME_FORMAT_STR = "%m/%d/%Y %I:%M:%S %p"

def get_sitemap():
    sitemap = requests.get("https://www.fandango.com/sitemap-theaters-01.xml").text

    metadata = (
        sitemap
        .split("<!-- ** ")[1]
        .split(" ** -->")[0]
        .split(", ")[:2]
    )

    sitemap_data = { 
        ["last_updated", "num_theatres"][i]: metadata_field.split(": ")[1]
            for i, metadata_field in enumerate(metadata)
        }

    return sitemap, sitemap_data

def _str_to_date(str: str) -> dt:
    return dt.strptime(str, TIME_FORMAT_STR)  # noqa: DTZ007

def _get_current_time() -> str:
    return dt.now(UTC).strftime(TIME_FORMAT_STR) # sitemap generation timestamp is in utc

def update_database(sitemap_str: str, db_data):
    sitemap = ET.fromstring(sitemap_str)

    # clean up STUPID NAMESPACES
    for e in sitemap.iter():
        if "{" in e.tag:
            e.tag = e.tag.split("}", 1)[1]

    sitemap_urls = [url.find("loc").text for url in sitemap]
    db_urls = [theatre["url"] for theatre in db_data["theatres"]]

    added_urls = set(sitemap_urls) - set(db_urls)
    removed_urls = set(db_urls) - set(sitemap_urls)

    print(f"{len(added_urls)} urls added")
    print(f"{len(removed_urls)} urls removed")

def main():
    sitemap, sitemap_data = get_sitemap()

    json_path = Path(__file__).parent / "fandango_theatres.json"
    with open(json_path) as db:
        db_data = json.load(db)
        
        if _str_to_date(sitemap_data["last_updated"]) > _str_to_date(db_data["last_updated"]):
            print("! Database is out of date !")
            update_database(sitemap, db_data)
            
        else:
            print("Database is up to date")

if __name__ == "__main__":
    main()