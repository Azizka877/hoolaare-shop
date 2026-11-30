import ast
import os
import shutil
from pathlib import Path

BACKEND = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# 1. apps/accounts/admin.py — version alignée sur les nouveaux modèles
# ---------------------------------------------------------------------------
ACCOUNTS_ADMIN = '''from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.accounts.models import SellerProfile, User


@admin.register(User)
class HoolaareUserAdmin(UserAdmin):
    list_display = (
        "username", "email", "phone", "role", "is_phone_verified", "is_staff",
    )
    list_filter = ("role", "is_phone_verified", "is_staff")
    search_fields = ("username", "email", "phone")
    fieldsets = UserAdmin.fieldsets + (
        ("Hoolaare", {
            "fields": ("role", "phone", "is_phone_verified", "otp_code", "otp_expires_at"),
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Hoolaare", {"fields": ("role", "phone")}),
    )


@admin.register(SellerProfile)
class SellerProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user", "id_type", "is_identity_verified", "is_store_checked", "created_at",
    )
    list_filter = ("is_identity_verified", "is_store_checked")
    search_fields = ("user__username", "id_type")
'''

SKIP_DIRS = {
    ".venv", "venv", "__pycache__", "migrations", ".git",
    "staticfiles", "media", "node_modules", ".idea", ".vscode",
}


def write_admin():
    target = BACKEND / "apps" / "accounts" / "admin.py"
    if not target.parent.is_dir():
        print("[ERREUR] apps/accounts introuvable — lance le script depuis backend/")
        raise SystemExit(1)
    if target.exists():
        shutil.copy2(target, target.with_suffix(target.suffix + ".bak"))
        note = "(ancien gardé en .bak)"
    else:
        note = "(nouveau)"
    target.write_text(ACCOUNTS_ADMIN, encoding="utf-8")
    print(f"[OK] apps/accounts/admin.py réécrit {note}\n")


def collect_model_names():
    """Noms définis dans chaque apps/<app>/models.py -> {'apps.<app>.models': {noms}}"""
    model_names = {}
    for models_py in sorted((BACKEND / "apps").glob("*/models.py")):
        app = models_py.parent.name
        dotted = f"apps.{app}.models"
        names = set()
        try:
            tree = ast.parse(models_py.read_text(encoding="utf-8"))
        except SyntaxError as e:
            print(f"[SYNTAXE] {models_py.relative_to(BACKEND)} : {e}")
            model_names[dotted] = names
            continue
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        names.add(t.id)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
        model_names[dotted] = names
    return model_names


def scan_stale_imports(model_names):
    """Détecte les imports de noms qui n'existent plus dans un models.py."""
    problems = []
    scanned = 0
    for root, dirs, files in os.walk(BACKEND):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in files:
            if not fn.endswith(".py"):
                continue
            py = Path(root) / fn
            rel = py.relative_to(BACKEND)
            parts = list(rel.with_suffix("").parts)
            if parts[-1] == "__init__":
                parts = parts[:-1]
            package = ".".join(parts[:-1])
            scanned += 1

            try:
                tree = ast.parse(py.read_text(encoding="utf-8"))
            except SyntaxError as e:
                problems.append((str(rel), e.lineno, "(fichier)", f"erreur de syntaxe : {e.msg}"))
                continue

            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom):
                    continue
                if node.level == 0:
                    base = node.module or ""
                else:
                    pkg_parts = package.split(".") if package else []
                    if node.level - 1 > len(pkg_parts):
                        continue
                    kept = pkg_parts[: len(pkg_parts) - (node.level - 1)]
                    base = ".".join(kept + ([node.module] if node.module else []))
                if not (base.startswith("apps.") and base.endswith(".models")):
                    continue
                if base not in model_names:
                    continue
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    if alias.name not in model_names[base]:
                        problems.append((str(rel), node.lineno, base, alias.name))

    print(f"[SCAN] {scanned} fichiers .py analysés.")
    if problems:
        print("\n[ATTENTION] Imports obsolètes détectés :")
        for rel, lineno, base, name in problems:
            print(f"  - {rel}:{lineno} -> « {name} » absent de {base}")
        print("\n>>> Colle-moi ce rapport dans le chat, je corrigerai ces fichiers.")
    else:
        print("[SCAN] Aucun import obsolète — tous les models importés existent.")


def main():
    print(f"Dossier backend détecté : {BACKEND}\n")
    write_admin()
    model_names = collect_model_names()
    apps_trouves = sorted(k.split(".")[1] for k in model_names)
    print(f"[SCAN] Apps analysées : {', '.join(apps_trouves)}\n")
    scan_stale_imports(model_names)
    print("\nEnchaîne avec :")
    print("  python manage.py check")
    print("  python manage.py makemigrations accounts stores catalog")
    print("  python manage.py migrate")


if __name__ == "__main__":
    main()