# Importer: watches the csv folder, converts each new CSV into one XML document and stores it
# in the XML database, where the watcher picks it up.
import asyncio
import time
import uuid

from utils.execute_query import execute_query

import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent

from utils.to_xml_converter import CSVtoXMLConverter

def get_csv_files_in_input_folder():
    return [os.path.join(dp, f) for dp, dn, filenames in os.walk(CSV_INPUT_PATH) for f in filenames if
            os.path.splitext(f)[1] == '.csv']

def generate_unique_file_name(directory):
    return f"{directory}/{str(uuid.uuid4())}.xml"

def convert_csv_to_xml(in_path, out_path):
    converter = CSVtoXMLConverter(in_path)
    with open(out_path, "w", encoding="utf-8") as file:
        file.write(converter.to_xml_str())

class CSVHandler(FileSystemEventHandler):
    def __init__(self, input_path, output_path):
        self._output_path = output_path
        self._input_path = input_path

        # watchdog only reports files created after it starts, so the CSVs that are already in
        # the folder (like the bundled dataset) are sent through the same handler by hand
        for file in [os.path.join(dp, f) for dp, dn, filenames in os.walk(input_path) for f in filenames]:
            event = FileCreatedEvent(os.path.join(CSV_INPUT_PATH, file))
            event.event_type = "created"
            self.dispatch(event)

    async def convert_csv(self, csv_path):
        # converted_documents remembers which CSVs were done, so a restart doesn't import them again
        converted_files = await self.get_converted_files()
        csv_filename = os.path.basename(csv_path)
        if csv_filename in converted_files:
            print(f"File '{csv_path}' has already been converted. Skipping.")
            return

        print(f"new file to convert: '{csv_path}'")

        xml_path = generate_unique_file_name(self._output_path)
        convert_csv_to_xml(csv_path, xml_path)
        print(f"new xml file generated: '{xml_path}'")

        query = "INSERT INTO converted_documents (src, file_size, dst) VALUES (%s, %s, %s)"
        params = (os.path.basename(csv_path), os.path.getsize(csv_path), os.path.basename(xml_path))
        execute_query(query, params)

        # The XML goes into the database as well as the xml folder, because the watcher and the
        # RPC server read it from there
        with open(xml_path, 'r', encoding='utf-8') as xml_file:
            xml_content = xml_file.read()

        query = "INSERT INTO imported_documents (file_name, xml) VALUES (%s, %s)"
        params = (os.path.basename(xml_path), xml_content)
        execute_query(query, params)

    async def get_converted_files(self):
        query = "SELECT src FROM converted_documents"
        result = execute_query(query)
        converted_files = [row[0] for row in result]

        return converted_files

    def on_created(self, event):
        if not event.is_directory and event.src_path.endswith(".csv"):
            asyncio.run(self.convert_csv(event.src_path))


if __name__ == "__main__":

    CSV_INPUT_PATH = "/csv"
    XML_OUTPUT_PATH = "/xml"

    observer = Observer()
    observer.schedule(
        CSVHandler(CSV_INPUT_PATH, XML_OUTPUT_PATH),
        path=CSV_INPUT_PATH,
        recursive=True)
    observer.start()

    # The observer runs in its own thread, so the main thread just has to stay alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        observer.join()
