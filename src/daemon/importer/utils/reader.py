from csv import DictReader


class CSVReader:

    def __init__(self, path, delimiter=','):
        self._path = path
        self._delimiter = delimiter

    # Yields one row at a time as a dict, so the whole CSV is never in memory at once
    def loop(self):
        with open(self._path, 'r', newline='', encoding='utf-8') as file:
            yield from DictReader(file, delimiter=self._delimiter)
