"""Apply the tracked app to a disposable, Flutter-generated Android scaffold."""
import argparse
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

SOURCE = Path(__file__).resolve().parent
NS = "http://schemas.android.com/apk/res/android"
ET.register_namespace("android", NS)


def attr(name):
    return f"{{{NS}}}{name}"


def overlay(target):
    target = target.resolve()
    if target == SOURCE or target.is_relative_to(SOURCE):
        raise ValueError("Use a separate generated workspace")
    main = target / "android/app/src/main"
    manifest = main / "AndroidManifest.xml"
    if not manifest.is_file():
        raise ValueError("Flutter Android scaffold missing")
    for folder in ("lib", "test", "assets"):
        destination = target / folder
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(SOURCE / folder, destination)
    for name in ("pubspec.yaml", "analysis_options.yaml"):
        shutil.copy2(SOURCE / name, target / name)
    tree = ET.parse(manifest)
    root = tree.getroot()
    if not any(x.get(attr("name")) == "android.permission.INTERNET" for x in root.findall("uses-permission")):
        root.insert(0, ET.Element("uses-permission", {attr("name"): "android.permission.INTERNET"}))
    app = root.find("application")
    if app is None:
        raise ValueError("Missing Android application")
    app.set(attr("label"), "AQL AI")
    app.set(attr("icon"), "@drawable/aql_icon")
    app.set(attr("allowBackup"), "false")
    app.set(attr("usesCleartextTraffic"), "false")
    app.set(attr("networkSecurityConfig"), "@xml/aql_network_security")
    tree.write(manifest, encoding="utf-8", xml_declaration=True)
    res = main / "res"
    (res / "xml").mkdir(parents=True, exist_ok=True)
    (res / "drawable").mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE / "assets/aql.png", res / "drawable/aql_icon.png")
    (res / "xml/aql_network_security.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<network-security-config>\n'
        '  <base-config cleartextTrafficPermitted="false"/>\n'
        '  <domain-config cleartextTrafficPermitted="true">\n'
        '    <domain includeSubdomains="false">127.0.0.1</domain>\n'
        '  </domain-config>\n'
        '</network-security-config>\n', encoding="utf-8")
    print("AQL Android overlay ready")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target", type=Path)
    overlay(parser.parse_args().target)
