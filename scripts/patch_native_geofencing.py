from __future__ import annotations

import argparse
from pathlib import Path


PACKAGE_NAME = "pioneiro_pro_geofencing"
IMPORT_LINE = (
    "import 'package:pioneiro_pro_geofencing/pioneiro_pro_geofencing.dart' "
    "as pioneiro_pro_geofencing;"
)
EXTENSION_LINE = "  pioneiro_pro_geofencing.Extension(),"


def patch_pubspec(pubspec: Path) -> None:
    text = pubspec.read_text(encoding="utf-8")
    if f"{PACKAGE_NAME}:" in text:
        return

    marker = "dependencies:\n"
    if marker not in text:
        raise RuntimeError("Bloco dependencies não encontrado no pubspec gerado.")

    addition = (
        f"{marker}"
        f"  {PACKAGE_NAME}:\n"
        f"    path: ../../native/{PACKAGE_NAME}\n"
    )
    pubspec.write_text(text.replace(marker, addition, 1), encoding="utf-8")


def patch_generated(generated_dart: Path) -> None:
    text = generated_dart.read_text(encoding="utf-8")

    if IMPORT_LINE not in text:
        marker = "import 'package:flet/flet.dart';"
        if marker not in text:
            raise RuntimeError(
                "Import base do Flet não encontrado em flet_generated.dart."
            )
        text = text.replace(marker, f"{marker}\n{IMPORT_LINE}", 1)

    if EXTENSION_LINE.strip() not in text:
        marker = "List<FletExtension> extensions = [\n"
        if marker not in text:
            raise RuntimeError(
                "Lista de extensões não encontrada em flet_generated.dart."
            )
        text = text.replace(marker, marker + EXTENSION_LINE + "\n", 1)

    generated_dart.write_text(text, encoding="utf-8")


def patch_ios_delegate(delegate: Path) -> None:
    """Register Flutter plugins in the iOS background geofencing engine."""
    text = delegate.read_text(encoding="utf-8")
    # The v2 pod/module is geofencing_service (not the old plugin name).
    import_line = "import geofencing_service"
    text = text.replace("import flutter_geofence_plugin\n", "")
    callback = (
        "    FlutterGeofencePlugin.setPluginRegistrantCallback { registry in\n"
        "      GeneratedPluginRegistrant.register(with: registry)\n"
        "    }\n"
    )
    if import_line not in text:
        if "import Flutter" not in text:
            raise RuntimeError("Import Flutter não encontrado no AppDelegate.")
        text = text.replace("import Flutter", "import Flutter\n" + import_line, 1)
    if "FlutterGeofencePlugin.setPluginRegistrantCallback" not in text:
        marker = "    return super.application("
        if marker not in text:
            raise RuntimeError("AppDelegate iOS sem retorno de inicialização esperado.")
        text = text.replace(marker, callback + marker, 1)
    delegate.write_text(text, encoding="utf-8")


def patch_project(project_root: Path, ios: bool = False) -> None:
    pubspec = project_root / "pubspec.yaml"
    generated_dart = project_root / "lib" / "flet_generated.dart"

    if not pubspec.exists():
        raise FileNotFoundError(f"pubspec.yaml não encontrado em {project_root}")
    if not generated_dart.exists():
        raise FileNotFoundError(
            f"flet_generated.dart não encontrado em {project_root}"
        )

    patch_pubspec(pubspec)
    patch_generated(generated_dart)
    if ios:
        patch_ios_delegate(project_root / "ios" / "Runner" / "AppDelegate.swift")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "project_root",
        nargs="?",
        default="build/flutter",
        help="Diretório do projeto Flutter gerado pelo Flet.",
    )
    parser.add_argument("--ios", action="store_true", help="Integra também o AppDelegate iOS.")
    args = parser.parse_args()
    patch_project(Path(args.project_root), ios=args.ios)


if __name__ == "__main__":
    main()
