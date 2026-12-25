"""The city's open data layers this project uses, and the fields kept from each.

Only the fields listed here are ever asked for, so names, e-mail addresses and other personal fields never leave the server.
Service: https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer/<id>
"""

SERVICE = "https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer"

#: name -> (layer id, fields kept, with geometry)
LAYERS = {
    "light_poles": (427, ["FACILITYID", "BADGEID", "POLEUSE", "POLESHAPE", "POLEMATERIAL", "POLEFINISH", "JOINTPOLE", "POLEHEIGHT", "LUMIARM",
                          "LUMIARMLENGTH", "POLEINSTALLDATE", "TSTYPE", "TSMASTARMLENGTH", "ISDUPLICATE", "POLESTATUS", "LASTUPDATE"], True),
    "light_fixtures": (425, ["FACILITYID", "BADGEID", "LIGHTLETTER", "LIGHTFIXTURETYPE", "LAMPTYPE", "MOUNTTYPE", "LIGHTSTATUS",
                             "LEDCOMMWATTAGE", "LUMENS", "LEDCONVERSIONDATE", "ISDUPLICATE", "POLEJOINSTATUS", "POLEJOINDISTANCE",
                             "LASTUPDATE"], True),
    "signals": (506, ["FACILITYID", "INTERSECTIONNAME1", "INTERSECTIONNAME2", "STATUS", "SHOPTYPE", "ORIGINALACTIVATIONDATE",
                      "DEACTIVATIONDATE", "LASTUPDATE"], True),
    "curbs": (498, ["FACILITYID", "STREETNAME", "CURBCOLOR", "CURBFUNCTION", "TIMERESTRICTION", "TIMELIMIT", "LASTUPDATE"], True),
    "sidewalks": (185, ["FACILITYID", "WIDTH", "COVERED", "LASTUPDATE"], True),
    "bike_racks": (417, ["FACILITYID", "RACKID", "RACKTYPE", "NUMBEROFRACKS", "BIKECAPACITY", "YEARINSTALLED", "LASTUPDATE"], True),
    "meters": (422, ["FACILITYID", "METERID", "METERTYPE", "PARKINGTYPE", "SECONDARYID", "IPSPOLE", "LATITUDE", "LONGITUDE",
                     "DEACTIVATED", "LASTUPDATE"], True),
    "bike_docks": (0, ["FACILITYID", "NAME", "YEAR", "DOCKS", "STATUS", "LASTUPDATE"], True),
    "bikeways": (418, ["FACILITYID", "STATUS", "YEARINSTALLED", "YEARENHANCED", "EXISTINGBIKEWAYCLASS", "BIKEPLAN2020",
                       "FULLSTREETNAME", "LASTUPDATE"], True),
    "heritage_trees": (511, ["FACILITYID", "FILENUMBER", "COMMONNAME", "SCIENTIFICNAME", "DIAMETER", "LOCATIONONSITE", "QUANTITY",
                             "LASTUPDATE"], True),
    "developments": (455, ["FACILITYID", "PROJECTNAME", "PROJECTTYPE", "PROJECTSTATUS", "BUILDINGHEIGHT", "LASTUPDATE"], True),
    # one polygon for the whole city: only its attributes are fetched
    "land_cover": (360, ["FACILITYID", "LANDCOVER", "NATURALCOVER", "VEGTYPE", "LASTUPDATE"], False),
}
