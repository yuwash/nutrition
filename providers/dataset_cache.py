import os
import os.path
import sys
from appdirs import user_data_dir
import dataset


class DatasetCache:
    def __init__(self, provider, cache_name="default_cache", api_version="1.0"):
        self.provider = provider
        self.cache_name = cache_name
        self.api_version = api_version
        self.data_path = user_data_dir("nutrition", "yuwash.eu")
        self.db_path = os.path.join(self.data_path, f"{cache_name}.db")
        self.cache_filename_pattern = os.path.join(
            self.data_path, f"{cache_name}_{{api_method}}_{{version}}"
        )

        if not os.path.exists(self.data_path):
            os.mkdir(self.data_path)
        self.db = dataset.connect("sqlite:///" + self.db_path)

    def get_cache_filename(self, api_method):
        return self.cache_filename_pattern.format(
            api_method=api_method, version=self.api_version
        )

    def prepare(self, api_methods, table_name, data_iterator_method):
        created_files = {}
        if os.path.exists(self.db_path):
            # Check if the database is populated, if so, skip download
            if self.db.get_table(table_name).count() > 0:
                return created_files

        print(f"Preparing cache {self.db_path}")

        for api_method in api_methods:
            cache_filename = self.get_cache_filename(api_method)
            if os.path.exists(cache_filename):
                continue

            print(f"Downloading data for {api_method}...")
            raw_data = self.provider.get_api_data(api_method)

            with open(cache_filename, 'wb') as cache_file:
                cache_file.write(raw_data)
                created_files[api_method] = cache_filename
            print(f"Downloaded data for {api_method}")

        print("Importing into database...")
        table = self.db[table_name]
        # Use the provider's method to iterate through structured data
        table.insert_many(tuple(data_iterator_method(self.get_cache_filename(api_method) for api_method in api_methods)))

        return created_files

    @property
    def db(self):
        return self._db

    @db.setter
    def db(self, value):
        self._db = value