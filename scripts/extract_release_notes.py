#!/usr/bin/env python3
"""
GeoPulse — Release Notes Generator
Extracts version-specific changelog notes from CHANGELOG.md and formats them
for GitHub Releases with release metadata, checksums, and installation guides.
"""

import argparse
import os
import re
import sys


def extract_changelog_section(changelog_path: str, version_tag: str) -> str:
    """Extract release notes for a specific version from CHANGELOG.md."""
    if not os.path.exists(changelog_path):
        return ""

    clean_version = version_tag.lstrip("v").strip()
    with open(changelog_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Match headers like `## [1.1.0] - 2026-11-30` or `## [v1.1.0] - 2026-11-30` or `## 1.1.0`
    pattern = re.compile(
        r"^##\s+\[?(?:v)?(" + re.escape(clean_version) + r")\]?.*?\n(.*?)(?=\n##\s+\[?v?\d|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(content)
    if match:
        return match.group(2).strip()

    return ""


def generate_release_notes(
    version_tag: str,
    changelog_path: str = "CHANGELOG.md",
    apk_path: str = None,
    sha256_path: str = None,
) -> str:
    """Construct full GitHub Release markdown notes."""
    clean_version = version_tag.lstrip("v").strip()
    extracted_notes = extract_changelog_section(changelog_path, version_tag)

    if not extracted_notes:
        extracted_notes = (
            f"### Highlights of {version_tag}\n\n"
            f"- Production release of the GeoPulse precision agriculture platform.\n"
            f"- Refer to [CHANGELOG.md](CHANGELOG.md) for full change history."
        )

    # Calculate or read checksum if provided
    checksum_info = ""
    file_size_info = ""
    apk_name = f"GeoPulse-{version_tag}.apk"

    if sha256_path and os.path.exists(sha256_path):
        with open(sha256_path, "r", encoding="utf-8") as f:
            sha256_val = f.read().split()[0].strip()
            checksum_info = f"`{sha256_val}`"

    if apk_path and os.path.exists(apk_path):
        size_bytes = os.path.getsize(apk_path)
        size_mb = size_bytes / (1024 * 1024)
        file_size_info = f"{size_mb:.2f} MB ({size_bytes:,} bytes)"
        apk_name = os.path.basename(apk_path)

    notes = [
        f"# GeoPulse {version_tag} — Release Notes",
        "",
        extracted_notes,
        "",
        "---",
        "",
        "## 📦 Package & Compatibility Specifications",
        "",
        "| Specification | Value |",
        "|---|---|",
        f"| **Release Version** | `{version_tag}` |",
        "| **Package ID** | `com.geopulse.app` |",
        "| **Minimum Android Version** | Android 8.0 Oreo (API 26) |",
        "| **Target Android Version** | Android 16 (API 37) |",
        f"| **APK File Name** | `{apk_name}` |",
    ]

    if file_size_info:
        notes.append(f"| **APK File Size** | {file_size_info} |")
    if checksum_info:
        notes.append(f"| **SHA-256 Checksum** | {checksum_info} |")

    notes.extend(
        [
            "| **Signing Scheme** | APK Signature Scheme v2 (RSA 2048-bit) |",
            "",
            "---",
            "",
            "## 📲 Android Installation Instructions (Sideloading)",
            "",
            "1. **Download APK:** Download the attached `"
            + apk_name
            + "` file onto your Android smartphone or tablet.",
            "2. **Allow Installation:** If prompted by your browser or file manager, tap **Settings** and enable **Allow from this source** (or *Install unknown apps*).",
            "3. **Install:** Tap **Install** and wait for the package installer to complete.",
            "4. **Launch & Permissions:** Open **GeoPulse**. Grant Notification and Location permissions when prompted to receive live weather squall and irrigation alerts.",
            "",
            "> [!IMPORTANT]",
            "> **Security Verification:** For security, verify the SHA-256 checksum of your downloaded APK before installing:",
            "> ```bash",
            "> # On Windows (PowerShell):",
            f"> Get-FileHash {apk_name} -Algorithm SHA256",
            ">",
            "> # On macOS / Linux:",
            f"> sha256sum {apk_name}",
            "> ```",
            "",
            "---",
            "",
            "## 🌾 Official Links",
            "- **GitHub Repository:** [https://github.com/252514034sclas/GeoPulse](https://github.com/252514034sclas/GeoPulse)",
            "- **All Releases:** [https://github.com/252514034sclas/GeoPulse/releases](https://github.com/252514034sclas/GeoPulse/releases)",
            "- **Report an Issue:** [https://github.com/252514034sclas/GeoPulse/issues](https://github.com/252514034sclas/GeoPulse/issues)",
        ]
    )

    return "\n".join(notes)


def main():
    parser = argparse.ArgumentParser(description="Generate GeoPulse GitHub Release Notes")
    parser.add_argument("--tag", required=True, help="Release tag (e.g. v1.1.0)")
    parser.add_argument("--changelog", default="CHANGELOG.md", help="Path to CHANGELOG.md")
    parser.add_argument("--apk", default=None, help="Path to compiled release APK")
    parser.add_argument("--sha256", default=None, help="Path to .sha256 checksum file")
    parser.add_argument("--output", default=None, help="Output markdown file path")

    args = parser.parse_args()
    notes = generate_release_notes(
        version_tag=args.tag,
        changelog_path=args.changelog,
        apk_path=args.apk,
        sha256_path=args.sha256,
    )

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(notes)
        print(f"Release notes written to {args.output}")
    else:
        print(notes)


if __name__ == "__main__":
    main()
