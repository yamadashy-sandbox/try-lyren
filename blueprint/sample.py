"""Write a made-up blueprint string: python3 sample.py [COPIES] > sample.txt"""
import base64, json, sys, zlib

copies = int(sys.argv[1]) if len(sys.argv) > 1 else 1
names = ["transport-belt"] * 5 + ["inserter"] * 3 + ["assembling-machine-1", "small-lamp"]
entities = [
    {"entity_number": i + 1, "name": name, "position": {"x": i + 0.5, "y": -1.5}}
    for i, name in enumerate(names * copies)
]
page = {"blueprint": {"item": "blueprint", "label": "sample é", "entities": entities,
                      "version": 562949954076673}}
packed = zlib.compress(json.dumps(page, separators=(",", ":")).encode(), 9)
print("0" + base64.b64encode(packed).decode())
