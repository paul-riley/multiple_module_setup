#!/usr/bin/env python3
"""
Populate metadata.json and Gemfile for multiple Puppet modules to make them
compatible with the Puppet Development Kit (PDK).

Behavior:
- If environment variable MODULES_DIR is set, use it without prompting
- Otherwise, prompt for modules directory with default /etc/puppetlabs/modules
- For each subdirectory that contains a manifests/ folder:
  - Ensure a metadata.json exists in the module root (copy from lib/metadata.json template if missing)
  - When created, set metadata.json["name"] to "{author}-{directory}" using the author from the new file and the module folder name
  - Ensure a Gemfile exists in the module root (copied from lib/Gemfile if missing)
  - Ensure a bin/ directory exists and contains "metadata-json-lint" and "rubocop" copied from ./lib/bin if they don't already exist
  - Ensure a .rubocop.yml exists in the module root (copied from lib/.rubocop.yml if missing)

Notes:
- The template is resolved relative to this script: ./lib/metadata.json
- Existing metadata.json files are preserved; no changes are made to them
- Requires Python 3 (invoked as "python3") with only standard libraries
  (json, os, shutil, sys, pathlib); no external packages are needed.
"""

import json
import os
import shutil
import sys
from pathlib import Path

# TODO: add a verification step to confirm Gemfile distribution across modules.

DEFAULT_MODULES_DIR = Path("/etc/puppetlabs/modules")


def prompt_modules_dir() -> Path:
  """Prompt the user for the modules directory with a default value."""
  try:
    user_input = input(
      f"What directory stores your modules? [default: {DEFAULT_MODULES_DIR}]: "
    ).strip()
  except EOFError:
    # Non-interactive environment; fall back to default
    user_input = ""

  return Path(user_input) if user_input else DEFAULT_MODULES_DIR


def resolve_modules_dir() -> Path:
  """Resolve modules directory.

  If env MODULES_DIR is set and non-empty, use it without prompting.
  Otherwise prompt with default /etc/puppetlabs/modules.
  """
  env_dir = os.environ.get("MODULES_DIR", "").strip()
  if env_dir:
    return Path(env_dir)
  return prompt_modules_dir()


def load_json(path: Path) -> dict:
  try:
    return json.loads(path.read_text(encoding="utf-8"))
  except Exception:
    # If unreadable or invalid JSON, start fresh from empty dict
    return {}


def ensure_metadata(module_dir: Path, metadata_template: Path, gemfile_template: Path) -> tuple[Path, bool, bool]:
  """Ensure metadata.json and Gemfile exist in module_dir.

  Always attempts to copy metadata.json from metadata_template when missing and
  copies Gemfile from gemfile_template when missing.

  Returns (metadata_path, metadata_created, gemfile_created)
  """
  metadata_target = module_dir / "metadata.json"
  metadata_created = False

  if not metadata_target.exists():
    try:
      shutil.copyfile(metadata_template, metadata_target)
      print(f"  → Copied template to {metadata_target}")
      metadata_created = True
    except Exception as e:
      print(f"  ! Failed to copy template to {metadata_target}: {e}")

  gemfile_target = module_dir / "Gemfile"
  gemfile_created = False
  if not gemfile_target.exists():
    if gemfile_template.exists():
      try:
        shutil.copyfile(gemfile_template, gemfile_target)
        print(f"  → Copied Gemfile to {gemfile_target}")
        gemfile_created = True
      except Exception as e:
        print(f"  ! Failed to copy Gemfile to {gemfile_target}: {e}")
    else:
      print(f"  ! Gemfile template missing: {gemfile_template}")

  return metadata_target, metadata_created, gemfile_created


def update_metadata_name(metadata_path: Path, module_name: str) -> bool:
  """Set the "name" field in metadata.json to "{author}-{module_name}".

  Reads the author from the current metadata.json and uses it to build the name.
  Returns True if a change was written, False otherwise.
  """
  data = load_json(metadata_path)
  original_name = data.get("name")
  author = str(data.get("author", "")).strip()
  new_name = f"{author}-{module_name}" if author else module_name

  if original_name == new_name:
    return False

  data["name"] = new_name
  try:
    metadata_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    if original_name is None:
      print(f"  → Set name: {new_name}")
    else:
      print(f"  → Updated name: {original_name} → {new_name}")
    return True
  except Exception as e:
    print(f"  ! Failed to update {metadata_path}: {e}")
    return False


def process_modules(modules_root: Path, metadata_template: Path, gemfile_template: Path, rubocop_template: Path, tools_src_dir: Path) -> None:
  if not modules_root.exists():
    print(f"❌ Error: Modules directory does not exist: {modules_root}")
    sys.exit(1)

  if not metadata_template.exists():
    print(f"❌ Error: Template not found: {metadata_template}")
    sys.exit(1)

  if not gemfile_template.exists():
    print(f"⚠️  Warning: Gemfile template not found: {gemfile_template}")
  if not rubocop_template.exists():
    print(f"⚠️  Warning: RuboCop config template not found: {rubocop_template}")

  processed = 0
  created = 0
  skipped_no_manifests = 0
  skipped_existing = 0
  tools_copied = 0
  tools_skipped = 0
  gemfiles_copied = 0
  rubocop_copied = 0

  for child in sorted(modules_root.iterdir()):
    if not child.is_dir() or child.name.startswith('.'):
      continue

    manifests_dir = child / "manifests"
    if not manifests_dir.is_dir():
      skipped_no_manifests += 1
      continue

    print(f"📦 Module: {child.name}")
    metadata_path, was_created, gemfile_copied = ensure_metadata(child, metadata_template, gemfile_template)
    if gemfile_copied:
      gemfiles_copied += 1

    if metadata_path.exists():
      if was_created:
        if update_metadata_name(metadata_path, child.name):
          created += 1
      else:
        print("  → metadata.json exists, leaving unchanged")
        skipped_existing += 1
    else:
      print("  ! metadata.json missing for module; skipping name update")

    # Ensure .rubocop.yml is present
    if ensure_rubocop_config(child, rubocop_template):
      rubocop_copied += 1

    # Ensure bin tools are present
    copied, skipped = ensure_bin_tools(child, tools_src_dir)
    tools_copied += copied
    tools_skipped += skipped
    processed += 1

  print("\nSummary:")
  print(f"  Processed modules:        {processed}")
  print(f"  Created metadata.json:    {created}")
  print(f"  Skipped (existing file):  {skipped_existing}")
  print(f"  Skipped (no manifests/):  {skipped_no_manifests}")
  print(f"  Bin tools copied:         {tools_copied}")
  print(f"  Bin tools already exist:  {tools_skipped}")
  print(f"  Gemfiles copied:          {gemfiles_copied}")
  print(f"  RuboCop configs copied:   {rubocop_copied}")


def ensure_bin_tools(module_dir: Path, tools_src_dir: Path) -> tuple[int, int]:
  """Ensure module_dir/bin contains metadata-json-lint and rubocop from tools_src_dir.

  Returns (copied_count, skipped_existing_count).
  """
  targets = ["metadata-json-lint", "rubocop"]
  copied = 0
  skipped = 0

  if not tools_src_dir.exists():
    print(f"  ! Tools source not found: {tools_src_dir}")
    return copied, skipped

  bin_dir = module_dir / "bin"
  try:
    bin_dir.mkdir(exist_ok=True)
  except Exception as e:
    print(f"  ! Failed to create bin dir {bin_dir}: {e}")
    return copied, skipped

  for name in targets:
    src = tools_src_dir / name
    dst = bin_dir / name
    if not src.exists():
      print(f"  ! Missing tool in template: {src}")
      continue
    if dst.exists():
      skipped += 1
      continue
    try:
      shutil.copyfile(src, dst)
      # Try to preserve executable bit if present
      try:
        src_mode = src.stat().st_mode
        os.chmod(dst, src_mode)
      except Exception:
        pass
      print(f"  → Copied tool: {dst}")
      copied += 1
    except Exception as e:
      print(f"  ! Failed to copy {src} to {dst}: {e}")

  return copied, skipped


def ensure_rubocop_config(module_dir: Path, rubocop_template: Path) -> bool:
  """Ensure module_dir/.rubocop.yml exists, copying from rubocop_template if missing.

  Returns True if the file was copied, False otherwise.
  """
  target = module_dir / ".rubocop.yml"
  if target.exists():
    return False
  if not rubocop_template.exists():
    print(f"  ! .rubocop.yml template missing: {rubocop_template}")
    return False
  try:
    shutil.copyfile(rubocop_template, target)
    print(f"  → Copied .rubocop.yml to {target}")
    return True
  except Exception as e:
    print(f"  ! Failed to copy .rubocop.yml to {target}: {e}")
    return False


def main() -> None:
  # Resolve template relative to this script location
  script_dir = Path(__file__).resolve().parent
  metadata_template = script_dir / "lib" / "metadata.json"
  gemfile_template = script_dir / "lib" / "Gemfile"
  rubocop_template = script_dir / "lib" / ".rubocop.yml"
  tools_src_dir = script_dir / "lib" / "bin"

  modules_root = resolve_modules_dir()
  process_modules(modules_root, metadata_template, gemfile_template, rubocop_template, tools_src_dir)


if __name__ == "__main__":
  main()
