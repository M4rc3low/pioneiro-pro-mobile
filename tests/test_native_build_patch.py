from pathlib import Path

from scripts.patch_native_geofencing import (
    EXTENSION_LINE,
    IMPORT_LINE,
    PACKAGE_NAME,
    patch_generated,
    patch_ios_delegate,
    patch_pubspec,
)


def test_patch_pubspec_adiciona_dependencia_local_uma_vez(tmp_path):
    pubspec = tmp_path / "pubspec.yaml"
    pubspec.write_text(
        "name: app\ndependencies:\n  flutter:\n    sdk: flutter\n",
        encoding="utf-8",
    )

    patch_pubspec(pubspec)
    patch_pubspec(pubspec)

    texto = pubspec.read_text(encoding="utf-8")
    assert texto.count(f"{PACKAGE_NAME}:") == 1
    assert f"path: ../../native/{PACKAGE_NAME}" in texto


def test_patch_generated_registra_extensao_uma_vez(tmp_path):
    generated = tmp_path / "flet_generated.dart"
    generated.write_text(
        "// GENERATED FILE — do not edit.\n"
        "import 'dart:convert';\n\n"
        "import 'package:flet/flet.dart';\n\n"
        "List<FletExtension> extensions = [\n"
        "  flet_geolocator.Extension(),\n"
        "];\n",
        encoding="utf-8",
    )

    patch_generated(generated)
    patch_generated(generated)

    texto = generated.read_text(encoding="utf-8")
    assert texto.count(IMPORT_LINE) == 1
    assert texto.count(EXTENSION_LINE.strip()) == 1


def test_patch_ios_delegate_registra_callback_uma_vez(tmp_path):
    delegate = tmp_path / "AppDelegate.swift"
    delegate.write_text(
        "import Flutter\nimport UIKit\n"
        "class AppDelegate: FlutterAppDelegate {\n"
        "    return super.application(application, didFinishLaunchingWithOptions: launchOptions)\n"
        "}\n",
        encoding="utf-8",
    )
    patch_ios_delegate(delegate)
    patch_ios_delegate(delegate)
    text = delegate.read_text(encoding="utf-8")
    assert text.count("import geofencing_service") == 1
    assert "import flutter_geofence_plugin" not in text
    assert text.count("FlutterGeofencePlugin.setPluginRegistrantCallback") == 1
    assert text.index("setPluginRegistrantCallback") < text.index("return super.application")


def test_flet_jni_override_compatible_with_generated_bindings():
    import tomllib

    root = Path(__file__).resolve().parents[1]
    with (root / "pyproject.toml").open("rb") as file:
        config = tomllib.load(file)
    assert config["tool"]["flet"]["flutter"]["pubspec"]["dependency_overrides"]["jni"] == "1.3.0"


def test_patch_ios_delegate_migra_import_legado(tmp_path):
    delegate = tmp_path / "AppDelegate.swift"
    delegate.write_text(
        "import Flutter\nimport flutter_geofence_plugin\nimport UIKit\n"
        "    FlutterGeofencePlugin.setPluginRegistrantCallback { registry in\n"
        "      GeneratedPluginRegistrant.register(with: registry)\n"
        "    }\n"
        "    return super.application(application, didFinishLaunchingWithOptions: launchOptions)\n",
        encoding="utf-8",
    )
    patch_ios_delegate(delegate)
    patch_ios_delegate(delegate)
    text = delegate.read_text(encoding="utf-8")
    assert "import flutter_geofence_plugin" not in text
    assert text.count("import geofencing_service") == 1
    assert text.count("FlutterGeofencePlugin.setPluginRegistrantCallback") == 1
