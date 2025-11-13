# module_setup

`pdk_setup.py` is a helper script to bootstrap common development and validation files across many Puppet modules so they are compatible with the Puppet Development Kit (PDK).

## What it does
- Copies a `metadata.json` template (from `lib/metadata.json` relative to this script) into each module that contains a `manifests/` directory if one does not already exist.
- Sets the `name` field for newly created metadata to `"{author}-{module_dir}"`.
- Copies a `Gemfile` template (from `lib/Gemfile`) when missing.
- Copies bin tools (`metadata-json-lint`, `rubocop`) from `lib/bin/` into each module's `bin/` directory when they are not present.
- Copies a RuboCop configuration file `.rubocop.yml` from `lib/.rubocop.yml` into modules that lack one.

It never overwrites existing module files; it only adds missing ones.

## Directory layout
```
multiple_module_setup/
  pdk_setup.py        # runner
  lib/
    metadata.json        # template metadata
    Gemfile              # template Gemfile
    .rubocop.yml         # template RuboCop configuration
    bin/
      metadata-json-lint # binstub template
      rubocop            # binstub template
```

## Usage
Interactive (prompt for modules dir) with Python 3:
```bash
python3 pdk_setup.py
```

Non-interactive (environment override):
```bash
export MODULES_DIR=/path/to/control-repo/site-modules
python3 pdk_setup.py
```

The script reports a summary of actions taken (counts of metadata created, Gemfiles copied, bin tools copied, RuboCop configs copied).

## Using PDK with prepared modules

Once you've run `pdk_setup.py` against your modules directory, each module should
have the basic files needed for common PDK workflows. From within an individual
module directory you can run:

```bash
pdk validate
```

This will run metadata, Puppet manifest, and Ruby style checks using the
Gemfile, RuboCop config, and metadata that `pdk_setup.py` created.

Note: `pdk test unit` is not currently wired up by this helper. You'll need to
add or adjust module-specific spec tests (and any additional dependencies) if
you want to run unit tests with PDK.

## Safety & behavior notes
- Existing `metadata.json`, `Gemfile`, `.rubocop.yml`, and existing bin tool files are left exactly as-is.
- If any template is missing a warning (or error for metadata template) is emitted and the script continues where safe.
- A TODO in the script suggests adding a verification pass to ensure Gemfile distribution; you can extend the script for stricter validation.

## Requirements

- Python 3 (tested with Python 3.x) available on your PATH as `python3`.
- Standard library modules only (`json`, `os`, `shutil`, `sys`, `pathlib`) are used; no third-party Python packages are required.


## Extending
Potential enhancements:
- `--dry-run` flag to preview changes.
- `--force` flag to allow overwrites.
- Parallel processing for large module sets.

## License

This project (module_setup) is licensed under the [Apache License, Version 2.0](./LICENSE).

You may use, copy, and distribute the code under the terms of that license. Contributions you submit are treated as being offered under the same Apache 2.0 terms unless you state otherwise. If you add third-party code that requires attribution, include or update a `NOTICE` file alongside `LICENSE`.
