#!/usr/bin/env python3
"""Classify runtime data using exact installed/source SPDX evidence."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'generator'))
from qt_licenses import Inventory, SourceInventory, allows
from runtime_layout import runtime_data_paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qt-root', type=Path, default=Path.home() / '.cache/bend-qt-generator/Qt/6.12.0/gcc_64')
    parser.add_argument('--flavor', choices=('lgpl', 'gpl'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sources', type=Path, help='Prepared exact source snapshots; use the maintainer venv with REUSE 5.1.1')
    args = parser.parse_args()
    qt = args.qt_root.resolve(); inventory = Inventory(qt); sources = SourceInventory(qt, inventory)
    included, excluded, unknown = [], [], []
    resolver = nullcontext(None)
    if args.sources:
        from source_licensing import Resolver
        resolver = Resolver(json.loads(args.sources.read_text())['sources'])
    with resolver as reuse:
        for path in runtime_data_paths(qt):
            relative = path.relative_to(qt).as_posix()
            if relative in inventory.files:
                evidence = inventory.files[relative]
                decision = allows(evidence['expression'], args.flavor)
                row = dict(path=relative, evidence=evidence)
                if decision is True:
                    row['evidence'] = inventory.binary(path, args.flavor)
            else:
                row = dict(path=relative, source=sources.match(path, args.flavor))
                # Check signed members even when an exact source file provides
                # their license. Substituting another permitted header would
                # still invalidate the framework's seal.
                evidence = inventory.framework_asset(path, row['source']['sha256'])
                if row['source']['candidates']:
                    if evidence:
                        row['source']['installer_member'] = evidence['installer_member']
                    if reuse:
                        row['source'] = reuse.resolve(row['source'], args.flavor)
                    decision = row['source']['allowed']
                else:
                    if evidence:
                        row = dict(path=relative, evidence=evidence)
                    decision = allows(evidence['expression'], args.flavor) if evidence else None
            (included if decision is True else excluded if decision is False else unknown).append(row)
    result = dict(schema=1, flavor=args.flavor, included=included, excluded=excluded, unknown=unknown,
        evidence_sha256={**inventory.evidence, **sources.evidence}, verification_complete=False,
        boundary='Exact file licensing evidence only; unknown origins/REUSE expressions, source delivery, module data dependencies and notices remain release requirements')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(f'Qt runtime data: {len(included)} permitted, {len(excluded)} excluded, {len(unknown)} unresolved')


if __name__ == '__main__':
    main()
