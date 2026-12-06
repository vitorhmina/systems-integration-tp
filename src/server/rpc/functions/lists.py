from functions.execute_query import execute_query

# The reports read the imported XML documents. XMLTABLE turns the XML into rows, so filters
# are ordinary SQL with bound parameters instead of values pasted into the XPath.

WINES = """
    SELECT DISTINCT w.name, w.points, w.country, w.province
    FROM public.imported_documents d,
         XMLTABLE('/WineReviews/Countries/Country/Provinces/Province/Wines/Wine' PASSING d.xml
                  COLUMNS name     text PATH '@name',
                          points   int  PATH '@points',
                          province text PATH '../../@name',
                          country  text PATH '../../../../@name') AS w
    WHERE NOT d.deleted
"""

# Comparison operators the points report accepts
OPERATORS = {">", "<", "=", ">=", "<=", "!="}


# 4 - List All Wines belonging to a country
def list_wines_country(country):
    query = f"SELECT DISTINCT name FROM ({WINES}) AS wines WHERE country = %s ORDER BY name"
    return [row[0] for row in execute_query(query, (country,))]


# 5 - List All Wines that match an input amount of points
def list_wines_amount_points(operator, points):
    if operator not in OPERATORS:
        raise ValueError(f"Unsupported operator: {operator}")
    query = f"SELECT DISTINCT name FROM ({WINES}) AS wines WHERE points {operator} %s ORDER BY name"
    return [row[0] for row in execute_query(query, (int(points),))]


# 6 - List Wineries grouped by Province
def list_wineries_per_province():
    query = """
        SELECT DISTINCT p.name AS province, w.name AS winery
        FROM public.imported_documents d,
             XMLTABLE('/WineReviews/Wineries/Winery' PASSING d.xml
                      COLUMNS name text PATH '@name', province_ref text PATH '@province_ref') AS w,
             XMLTABLE('/WineReviews/Countries/Country/Provinces/Province' PASSING d.xml
                      COLUMNS id text PATH '@id', name text PATH '@name') AS p
        WHERE NOT d.deleted AND p.id = w.province_ref
        ORDER BY province, winery
    """
    return [{"province": province, "winery": winery} for province, winery in execute_query(query)]


# 7 - List Wineries ordered by Name
def list_wineries_ord_name():
    query = """
        SELECT DISTINCT w.name
        FROM public.imported_documents d,
             XMLTABLE('/WineReviews/Wineries/Winery' PASSING d.xml COLUMNS name text PATH '@name') AS w
        WHERE NOT d.deleted
        ORDER BY w.name
    """
    return [row[0] for row in execute_query(query)]


# 8 - List Average Points of Wines of a Province (None if the province has no wines)
def list_avg_points_wines_province(province):
    query = f"SELECT AVG(points) FROM ({WINES}) AS wines WHERE province = %s"
    results = execute_query(query, (province,))
    return float(results[0][0]) if results and results[0][0] is not None else None


def list_countries():
    query = """
        SELECT DISTINCT c.name
        FROM public.imported_documents d,
             XMLTABLE('/WineReviews/Countries/Country' PASSING d.xml COLUMNS name text PATH '@name') AS c
        WHERE NOT d.deleted AND c.name <> ''
        ORDER BY c.name
    """
    return [row[0] for row in execute_query(query)]
