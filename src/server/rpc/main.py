# XML-RPC server with the reports. It reads the XML documents straight from the XML database,
# and the reports API (src/api/proc) is its only client.
import signal, sys

from xmlrpc.server import SimpleXMLRPCServer
from xmlrpc.server import SimpleXMLRPCRequestHandler
from functions.lists import (list_countries, list_wines_country, list_wines_amount_points,
                             list_wineries_per_province, list_wineries_ord_name,
                             list_avg_points_wines_province)

PORT = int(sys.argv[1]) if len(sys.argv) >= 2 else 9000

if __name__ == "__main__":
    class RequestHandler(SimpleXMLRPCRequestHandler):
        rpc_paths = ('/RPC2',)

    with SimpleXMLRPCServer(('0.0.0.0', PORT), requestHandler=RequestHandler, allow_none=True) as server:
        server.register_introspection_functions()

        def signal_handler(signum, frame):
            print("received signal")
            server.server_close()

            print("exiting, gracefully")
            sys.exit(0)

        # docker compose stop sends SIGTERM. Closing the socket here lets the container stop
        # straight away instead of being killed after the timeout.
        signal.signal(signal.SIGTERM, signal_handler)
        signal.signal(signal.SIGHUP, signal_handler)
        signal.signal(signal.SIGINT, signal_handler)

        # Only the reports are exposed, never a way to run arbitrary queries
        for report in (list_countries, list_wines_country, list_wines_amount_points,
                       list_wineries_per_province, list_wineries_ord_name,
                       list_avg_points_wines_province):
            server.register_function(report)
            print(f"Registered {report.__name__}")

        print(f"Starting the RPC Server in port {PORT}...")
        server.serve_forever()
