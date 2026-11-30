
import pathlib

APPS = [
    "core", "accounts", "stores", "catalog", "orders",
    "payments", "shipments", "disputes", "notifications",
]

for name in APPS:
    path = pathlib.Path(f"apps/{name}/apps.py")
    if not path.exists():
        print(f"MANQUANT  : {path}")
        continue
    text = path.read_text(encoding="utf-8")
    original = text
    text = text.replace(f"name = '{name}'", f"name = 'apps.{name}'")
    text = text.replace(f'name = "{name}"', f'name = "apps.{name}"')
    if text != original:
        path.write_text(text, encoding="utf-8")
        print(f"CORRIGE   : {path}")
    else:
        print(f"A VERIFIER: {path} (motif non trouvé — montre-moi ce fichier)")