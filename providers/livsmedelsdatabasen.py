from __future__ import print_function
import sys
from bs4 import BeautifulSoup
import requests
import nutrition
from . import dataset_cache


class LivsmedelsdatabasenNutritionProvider(object):
    """use the Livsmedelsdatabasen API of the Livsmedelsverket"""
    TABLE_NAME = "food_nutrition_facts"

    api_url = "http://www7.slv.se/apilivsmedel/LivsmedelService.svc/Livsmedel/"
    api_version = "20230101"
    api_url_suffixes = dict(
        naringsvarde="Naringsvarde/",
        klassificering="Klassificering/",
    )
    food_livsmedel = dict(
        number="Nummer",
        name="Namn",
    )
    nutrition_facts_forkortning = {
        nutrition.NutritionFactsAttr.energy: "Ener",
        nutrition.NutritionFactsAttr.fat: "Fett",
        nutrition.NutritionFactsAttr.saturates: "Mfet",
        nutrition.NutritionFactsAttr.carbohydrates: "Kolh",
        nutrition.NutritionFactsAttr.sugars: "Mono/disack",
        nutrition.NutritionFactsAttr.protein: "Prot",
        nutrition.NutritionFactsAttr.phosphorous: "P",
        nutrition.NutritionFactsAttr.iodine: "I",
        nutrition.NutritionFactsAttr.iron: "Fe",
        nutrition.NutritionFactsAttr.calcium: "Ca",
        nutrition.NutritionFactsAttr.potassium: "K",
        nutrition.NutritionFactsAttr.magnesium: "Mg",
        nutrition.NutritionFactsAttr.sodium: "Na",
        nutrition.NutritionFactsAttr.salt: "NaCl",
        nutrition.NutritionFactsAttr.selenium: "Se",
        nutrition.NutritionFactsAttr.zinc: "Zn",
    }

    def __init__(self):
        self.cache = dataset_cache.DatasetCache(self)
        self.cache.prepare(
            self.api_url_suffixes.keys(),
            self.TABLE_NAME,
            self.iter_food_nutrition_facts,
        )

    def get_api_data(self, api_method):
        response = requests.get(self.get_full_url(api_method))
        return response.content

    def get_soup(self, api_method):
        return BeautifulSoup(self.cache.get_raw_data(api_method), "xml")

    @classmethod
    def get_basic_food_data(cls, food_soup):
        data = {
            key: food_soup.find(tag_name).string
            for key, tag_name in cls.food_livsmedel.items()
        }
        data["number"] = int(data["number"])
        return data

    @staticmethod
    def get_nutrition_facts_value(raw_value):
        return float(
            raw_value.replace(",", ".", 1)  # European format
            .replace("\xa0", "")  # non-breaking space
        )

    def iter_food_nutrition_facts(self):
        soup = self.get_soup("naringsvarde")
        for food_elem in soup("Livsmedel"):
            try:
                nutrition_facts_elem = food_elem.Naringsvarden
            except AttributeError:
                continue
            data = self.get_basic_food_data(food_elem)
            data.update(**{
                key.name: self.get_nutrition_facts_value(value_elem.string)
                for key, forkortning
                in self.nutrition_facts_forkortning.items()
                if (
                    parent := next((
                        elem.parent for elem
                        in nutrition_facts_elem.find_all(
                            "Forkortning", string=forkortning)
                        if (value_elem := elem.parent.find("Varde"))
                        and elem.parent.find(
                            "Enhet",
                            string="{:~}".format(nutrition.DEFAULT_UNITS[key])
                        )
                    ), None)
                )
            })
            yield data

    def get_food_nutrition_facts(self, food_name):
        entry = self.cache.db[self.TABLE_NAME].find_one(name=food_name)
        if not entry:
            return None
        return {
            attr: nutrition.NutritionFactsField(attr, value)
            for attr in nutrition.NutritionFactsAttr
            if (value := entry.get(attr.name))
        }

    def query_food_names(self, keyword):
        table_name = "food_nutrition_facts"
        table = self.db[table_name]
        entries = table.find(name={"like": "%{}%".format(keyword)})
        return [entry["name"] for entry in entries]

    def get_full_url(self, api_method):
        return (
            self.api_url
            + self.api_url_suffixes[api_method]
            + self.api_version
        )
    

