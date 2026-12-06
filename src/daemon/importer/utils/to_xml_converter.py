import xml.etree.ElementTree as ET

from utils.reader import CSVReader
from entities.country import Country
from entities.province import Province
from entities.wine import Wine
from entities.winery import Winery
from entities.taster import Taster


class CSVtoXMLConverter:

    def __init__(self, path):
        self._reader = CSVReader(path)

    def to_xml(self):
        countries = {}
        provinces = {}
        tasters = {}
        wineries = {}
        wines = {}
        skipped = 0

        # One pass over the CSV. Each entity is created the first time it appears, so every
        # reference points at the same object, and so the same id, throughout the document.
        for row in self._reader.loop():
            if not row["country"] or not row["province"]:
                # A review with no country or province can't be placed on the map or in a report
                skipped += 1
                continue

            country = countries.get(row["country"])
            if country is None:
                country = countries[row["country"]] = Country(row["country"])

            province_key = (row["country"], row["province"])
            province = provinces.get(province_key)
            if province is None:
                province = provinces[province_key] = Province(name=row["province"], country=country)
                country.add_province(province)

            # About a fifth of the reviews have no taster
            taster = None
            if row["taster_name"]:
                taster = tasters.get(row["taster_name"])
                if taster is None:
                    taster = tasters[row["taster_name"]] = Taster(row["taster_name"], row["taster_twitter_handle"])

            winery = wineries.get(row["winery"])
            if winery is None:
                winery = wineries[row["winery"]] = Winery(row["winery"], province)

            # The title (winery, vintage, designation and region) identifies a wine. The
            # designation alone is often empty or shared ("Reserve"), so it can't be the key.
            if row["title"] not in wines:
                wine = wines[row["title"]] = Wine(
                    name=row["title"],
                    points=row["points"],
                    price=row["price"],
                    variety=row["variety"],
                    province=province,
                    taster=taster,
                    winery=winery,
                )
                province.add_wine(wine)

        if skipped:
            print(f"Skipped {skipped} reviews with no country or province")
        print(f"Read {len(countries)} countries, {len(provinces)} provinces, {len(tasters)} tasters, "
              f"{len(wineries)} wineries and {len(wines)} wines")

        # Countries hold their provinces and wines. Wineries and tasters are listed once at the
        # top level instead, and the wines refer to them by id.
        root_el = ET.Element("WineReviews")

        countries_el = ET.SubElement(root_el, "Countries")
        for country in countries.values():
            countries_el.append(country.to_xml())

        wineries_el = ET.SubElement(root_el, "Wineries")
        for winery in wineries.values():
            wineries_el.append(winery.to_xml())

        tasters_el = ET.SubElement(root_el, "Tasters")
        for taster in tasters.values():
            tasters_el.append(taster.to_xml())

        return root_el

    def to_xml_str(self):
        root = self.to_xml()
        ET.indent(root)
        return ET.tostring(root, encoding="unicode")
