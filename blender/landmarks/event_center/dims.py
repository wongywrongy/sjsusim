import json


def write(path, frame, reg):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"doors": len(reg.doors)}, f)
