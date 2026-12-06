from csv import DictReader


class CSVReader:

    def __init__(self, path, delimiter=','):
        self._path = path
        self._delimiter = delimiter

    def loop(self):
        with open(self._path, 'r', newline='', encoding='utf-8') as file:
            yield from DictReader(file, delimiter=self._delimiter)
