"""Writes the D&RGW stock cars into RioGrandeStock/Definitions.json: the single deck 39000 series
(1937, folio F-65) and the double deck 36000 series (1939-40, F-60), and their "Rio Grande"
scheme. The bodies are blender/stockcar.py's, fitted by RioGrandeStock.dll (StockCar.cs); each car
rides on the game's 1937 AAR 40 ft boxcar for its end gear, on its diagram's trucks (Andrews;
Bettendorf spring plank), with the diagram's truck centres, capacity and light weight. The
length puts the coupler's pulling face 0.08 m inside each end sill (blender/stockcar.py COUPLER),
which is where it looked right in game: the diagram's 1'-9" (over the pulling faces, free) sets
the game's coupler, and the brake hose's angle cock with it, too far out.

The lettering follows the photo of narrow gauge 5706 at Chama (1999): black, the flying
"Rio Grande" in white on the high lettering board toward the B end, "D & R G W" and the number
on the low boards toward the A end. The boards are each diagram's: (y0, y1, z0, z1) on the +X
side in blender/stockcar.py's frame (+Y the B end), mirrored end for end on the -X side, with
the decals on their faces.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEFS = os.path.join(HERE, "..", "RioGrandeStock", "Definitions.json")
SCHEME = "jamesplotts/rgw-stock-car-rio-grande"
FT, IN = 0.3048, 0.0254
RIGHT = [0, 0.707106769, 0, -0.707106769]  # facing +X
LEFT = [0, 0.707106769, 0, 0.707106769]    # facing -X

CARS = {
    "jamesplotts/rgw-stock-car": dict(
        name="D&RGW 39000 Stock Car", description="D&RGW 40 ft stock car of 1937 (39000-39099), after the folio diagram F-65",
        number="39000", trucks="rr/truck.andrews.type-a", separation=29 * FT + 4.75 * IN, length=39 * FT + 5 * IN - 0.16,
        capacity=88000, weight=39200, price=900, board_x=1.43,
        boards={"script": (2.58, 5.23, 2.68, 3.05), "mark": (-4.56, -1.38, 1.91, 2.25), "number": (-3.73, -2.25, 1.54, 1.71)}),
    "jamesplotts/rgw-stock-car-double": dict(
        name="D&RGW 36000 Double Deck Stock Car", description="D&RGW double deck stock car of 1939-40 (36000-36099), after the folio diagram F-60",
        number="36000", trucks="rr/truck.bettendorf.conventional", separation=27 * FT + 3 * IN, length=37 * FT + 0.625 * IN - 0.16,
        capacity=88000, weight=41000, price=950, board_x=1.47,
        boards={"script": (2.46, 4.89, 2.69, 3.02), "mark": (-4.41, -1.30, 1.97, 2.29), "number": (-3.61, -2.10, 1.59, 1.81)}),
}

# (key, content, style class, the decal's size inside its board)
LETTERING = [
    ("script", "Image", "rgwStockScript", (2.3, 0.30)),
    ("mark", "Text", "lettering, rgwStockMark", (2.9, 0.28)),
    ("number", "RoadNumber", "lettering, roadNumber", (1.4, 0.16)),
]

STYLES = {
    "Renderer.body": {"color": "141414", "customize-color": "Body"},
    "Renderer.roof": {"color": "141414", "customize-color": "Roof"},
    "Renderer.frame": {"color": "101010", "customize-color": "Frame"},
    "Decal.lettering": {"color": "F2F2F2", "font-family": "serif", "customize-color": "Lettering"},
    "Decal.rgwStockMark": {"text": "D & R G W", "customize-text": "Reporting Mark"},
    "Decal.rgwStockScript": {"image": "jamesplotts-stock/rgw-1939-flying.png", "color": "F2F2F2"},
}


def decal(name, content, style_class, pos, size, rot):
    d = {"kind": "Decal", "size": [size[0], size[1], 0.3], "content": content, "styleClass": style_class,
         "name": name, "transform": {"position": pos, "rotation": rot, "scale": [1, 1, 1]},
         "parent": None, "enabled": True}
    if content == "Image":
        d["image"] = None
    return d


def components(car):
    comps = {}
    for key, content, cls, size in LETTERING:
        y0, y1, z0, z1 = car["boards"][key]
        y, z = (y0 + y1) / 2, (z0 + z1) / 2
        x = car["board_x"]
        # Blender's +Y (the B end) is the game's +Z; its Z up is the game's Y.
        comps[f"rgw-stock-{key}-1"] = decal(f"Rio Grande Stock Car {key.title()} 1", content, cls,
                                            [x, round(z, 3), round(y, 3)], list(size), RIGHT)
        comps[f"rgw-stock-{key}-2"] = decal(f"Rio Grande Stock Car {key.title()} 2", content, cls,
                                            [-x, round(z, 3), round(-y, 3)], list(size), LEFT)
    return comps


def main():
    with open(DEFS) as f:
        defs = json.load(f)
    objects = [o for o in defs["objects"] if o["identifier"] not in list(CARS) + [SCHEME]]
    for ident, car in CARS.items():
        objects.append({
            "identifier": ident,
            "metadata": {"name": car["name"], "description": car["description"], "tags": [],
                         "credits": "Modelled from the D&RGW freight car folio by jamesplotts"},
            "definition": {
                "kind": "Car", "modelIdentifier": "rr/xm-1937-aar-40ft-boxcar", "carType": "XM",
                "visibleInPlacer": True, "basePrice": car["price"], "baseRoadNumber": car["number"],
                "weightEmpty": car["weight"], "truckIdentifier": car["trucks"],
                "loadSlots": [{"maximumCapacity": float(car["capacity"]), "loadUnits": "Pounds", "requiredLoadIdentifier": ""}],
                "truckSeparation": round(car["separation"], 3), "length": round(car["length"], 3),
                "couplerHeight": 0.88, "airHosePosition": [-0.3465, 0.9282, 0.06], "brakeAnimations": [],
                "maximumCurveDegrees": 40.0, "defaultProperties": {},
                "styles": STYLES, "components": components(car),
            },
        })
    objects.append({
        "identifier": SCHEME,
        "metadata": {"name": "Rio Grande", "description": "Black with the flying Rio Grande, as 5706", "tags": [], "credits": "jamesplotts"},
        "definition": {"kind": "CarStyle", "name": "Rio Grande", "carIdentifiers": list(CARS), "styles": STYLES},
    })
    defs["objects"] = objects
    with open(DEFS, "w") as f:
        json.dump(defs, f, indent=2)
        f.write("\n")
    print(DEFS, len(objects), "objects")


if __name__ == "__main__":
    main()
