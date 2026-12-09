#!/usr/bin/env python3
"""Verify the selected Qt build's module licensing and restricted profiles."""
import argparse
import hashlib
import json
import os
import plistlib
from pathlib import Path
import sys
import struct
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'generator'))
from qt_licenses import Inventory, SourceInventory, allows
import macos_deployment


def check_framework_deployment():
    # A minimal universal container exercises the binary fingerprint independent
    # of Apple's signing service. Native CI also signs the actual Qt frameworks.
    def image(code, signature):
        cpu = 0x0100000c
        payload = struct.pack('<8I', 0xfeedfacf, cpu, 0, 6, 2, 88, 0, 0)
        data = b'LINKEDIT'
        offset = len(payload) + 88 + len(code)
        payload += struct.pack('<II16s4Q4I', 0x19, 72, b'__LINKEDIT', 4096, 4096,
            offset, len(data) + len(signature), 1, 1, 0, 0)
        payload += struct.pack('<4I', 0x1d, 16, offset + len(data), len(signature))
        payload += code + data + signature
        fat = struct.pack('>7I', 0xcafebabe, 1, cpu, 0, 32, len(payload), 4)
        return fat.ljust(32, b'\0') + payload

    with tempfile.TemporaryDirectory(prefix='bend-qt-framework-deployment-') as tmp:
        kit = Path(tmp) / 'sdk'
        framework = kit / 'lib/Test.framework'
        version = framework / 'Versions/A'
        header = version / 'Headers/private.h'
        seal = version / '_CodeSignature/CodeResources'
        native = version / 'Test'
        for path, contents in ((header, b'SPDX-License-Identifier: GPL-3.0-only'),
                               (native, image(b'code', b'signed')), (seal, b'seal')):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        (framework / 'Versions/Current').symlink_to('A')
        (framework / 'Headers').symlink_to('Versions/Current/Headers')
        files = {path.relative_to(kit).as_posix(): path for path in (native, header, seal)}
        hashes = {n: hashlib.sha256(path.read_bytes()).hexdigest() for n, path in files.items()}

        def sign(deployed):
            (deployed / 'Versions/A/Test').write_bytes(image(b'code', b'new signature'))
            (deployed / 'Versions/A/_CodeSignature/CodeResources').write_bytes(b'new seal')

        with patch.object(macos_deployment, '_sign', sign), patch.object(macos_deployment, '_check_signature'):
            receipt = macos_deployment.stage(kit, Path(tmp) / 'stage', files, hashes)
            root, omitted, changed = macos_deployment.verify(kit, receipt, files, hashes)
            assert omitted == {header.relative_to(kit).as_posix()} and header.is_file()
            assert changed.keys() == files.keys() - omitted
            binary = native.relative_to(kit)
            (root / binary).write_bytes(image(b'evil', b'new signature'))
            forged = json.loads(receipt.read_text())
            forged['changed'][binary.as_posix()]['sha256'] = hashlib.sha256((root / binary).read_bytes()).hexdigest()
            receipt.write_text(json.dumps(forged))
            try:
                macos_deployment.verify(kit, receipt, files, hashes)
            except ValueError as error:
                assert 'machine code' in str(error), error
            else:
                raise AssertionError('Changed framework code accepted as a signing operation')


def check_signed_member():
    with tempfile.TemporaryDirectory(prefix='bend-qt-signed-member-') as tmp:
        kit = Path(tmp)
        for directory in ('sbom', 'lib', 'include/QtCore'):
            (kit / directory).mkdir(parents=True)
        (kit / 'include/QtCore/qtcoreversion.h').write_text('#define QTCORE_VERSION_STR "6.12.0"\n')
        version = kit / 'lib/Test.framework/Versions/A'
        header = version / 'Headers/feature.h'
        header.parent.mkdir(parents=True)
        header.write_text('// SPDX-License-Identifier: GPL-3.0-only\n')
        native = version / 'Test'
        native.write_bytes(b'\xcf\xfa\xed\xfesigned')
        seal = version / '_CodeSignature/CodeResources'
        seal.parent.mkdir()
        seal.write_bytes(plistlib.dumps({'files2': {'Headers/feature.h':
            {'hash2': hashlib.sha256(header.read_bytes()).digest()}}}))
        sbom = kit / 'sbom/test.spdx.json'
        sbom.write_text(json.dumps(dict(files=[dict(SPDXID='SPDXRef-File',
            fileName=native.relative_to(kit).as_posix(), licenseConcluded='LGPL-3.0-only',
            checksums=[dict(algorithm='SHA1', checksumValue='0' * 40)])])))
        archive = dict(sha256='1' * 64, files={path.relative_to(kit).as_posix():
            hashlib.sha256(path.read_bytes()).hexdigest() for path in (native, sbom, header, seal)})
        (kit / 'installer-members.json').write_text(json.dumps(dict(version='6.12.0',
            archives={'https://example.invalid/fixture.7z': archive})))
        with patch.dict(os.environ, BQT_QT_ARCHIVES=tmp):
            inventory = Inventory(kit)
            assert inventory.binary(native, 'gpl')['signed_installer_member']['archive_sha256'] == archive['sha256']
            checksum = hashlib.sha256(header.read_bytes()).hexdigest()
            asset = inventory.framework_asset(header, checksum)
            assert asset['sealed_sha256'] == checksum and allows(asset['expression'], 'lgpl') is False
            header.unlink()
            try:
                Inventory(kit).framework_asset(seal, hashlib.sha256(seal.read_bytes()).hexdigest())
            except ValueError as error:
                assert 'Missing or external sealed framework member' in str(error), error
            else:
                raise AssertionError('Omitted signed header accepted')
            for file in (native, sbom):
                original = file.read_bytes()
                file.write_bytes(original + b' ')
                try:
                    Inventory(kit).binary(native, 'gpl')
                except ValueError as error:
                    assert 'differs from the original installer' in str(error), error
                else:
                    raise AssertionError('Changed signed file or SPDX accepted: ' + str(file))
                file.write_bytes(original)


def main():
    check_signed_member()
    check_framework_deployment()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qt-root', type=Path, default=Path.home() / '.cache/bend-qt-generator/Qt/6.12.0/gcc_64')
    parser.add_argument('--work', type=Path, default=ROOT / 'build/runtime-license-check')
    args = parser.parse_args()
    work = args.work.resolve(); work.mkdir(parents=True, exist_ok=True)
    inventory = Inventory(args.qt_root)
    sources = SourceInventory(args.qt_root, inventory)
    qml_source = sources.match(args.qt_root / 'qml/QtTest/TestCase.qml', 'lgpl')
    assert qml_source['allowed'] is True and qml_source['exact_source_match'], qml_source
    modules = json.loads((ROOT / 'generator/qt612/profile.json').read_text())['qt_modules']
    modules = sorted(set(modules) | {'QtCharts', 'QtDataVisualization'})
    lgpl = inventory.distribution(modules, 'lgpl')
    gpl = inventory.require(modules, 'gpl')
    assert not lgpl['unknown'], lgpl['unknown']
    excluded = {row['module'] for row in lgpl['excluded']}
    assert {'QtGraphs', 'QtCharts', 'QtDataVisualization', 'QtQuick3D', 'QtHttpServer', 'QtCanvasPainter'} <= excluded
    assert {'QtCore', 'QtGui', 'QtWidgets', 'QtQuick', 'QtQml', 'QtMultimedia', 'QtWebSockets'} <= {
        row['module'] for row in lgpl['included']}
    assert allows('LGPL-3.0-only AND GPL-3.0-only', 'lgpl') is False
    assert allows('LicenseRef-Qt-Commercial OR (LGPL-3.0-only AND BSD-3-Clause)', 'lgpl') is True
    assert allows('LGPL-3.0-only AND LicenseRef-Unreviewed', 'lgpl') is None
    assert allows('LGPL-NOT-A-LICENSE', 'lgpl') is None
    assert allows('GPL-NOT-A-LICENSE', 'gpl') is None
    assert allows('GPL-3.0-only WITH Qt-GPL-exception-1.0', 'lgpl') is False
    assert allows('GPL-3.0-only WITH Qt-GPL-exception-1.0', 'lgpl', code_generator=True) is True
    assert allows('GPL-3.0-only', 'lgpl', code_generator=True) is False
    assert allows('LGPL-3.0-only WITH Qt-GPL-exception-1.0', 'lgpl', code_generator=True) is None
    qsb = inventory.code_generator('bin/qsb')
    rcc = inventory.code_generator('libexec/rcc')
    profile = json.loads((ROOT / 'generator/qt612-lgpl/profile.json').read_text())
    assert profile['package_name'] == 'qt' and profile['license_flavor'] == 'lgpl'
    assert set(profile['qt_modules']) == {row['module'] for row in lgpl['included']}
    inventory.require(profile['qt_modules'], 'lgpl')
    core = inventory.binary('lib/libQt6Core.so.6', 'lgpl')
    assert core['sha256'] and core['path'].endswith('6.12.0')
    try:
        inventory.binary('lib/libQt6Graphs.so.6', 'lgpl')
    except ValueError:
        pass
    else:
        raise AssertionError('A GPL runtime binary entered the LGPL distribution')
    # A matching module name cannot authorize modified/unlisted binary bytes.
    with tempfile.TemporaryDirectory(prefix='bend-qt-license-') as temporary:
        fixture = Path(temporary); (fixture / 'sbom').mkdir(); (fixture / 'lib').mkdir()
        binary = fixture / 'lib/libExample.so'; binary.write_bytes(b'original')
        data = dict(files=[dict(SPDXID='SPDXRef-binary', fileName='./lib/libExample.so',
            licenseConcluded='LGPL-3.0-only', checksums=[dict(algorithm='SHA256',
                checksumValue=hashlib.sha256(binary.read_bytes()).hexdigest())])])
        (fixture / 'sbom/test.spdx.json').write_text(json.dumps(data))
        checked = Inventory(fixture); checked.binary('lib/libExample.so', 'lgpl')
        binary.write_bytes(b'modified')
        try:
            checked.binary('lib/libExample.so', 'lgpl')
        except ValueError as error:
            assert 'differs' in str(error)
        else:
            raise AssertionError('SPDX evidence accepted modified binary bytes')
        # An unordered SPDX license-ID set cannot be treated as an OR license.
        datafile = fixture / 'asset.png'; datafile.write_bytes(b'fixture asset bytes')
        digest = hashlib.sha1(datafile.read_bytes()).hexdigest()
        (fixture / 'sbom/test.source.spdx').write_text('FileName: ./asset.png\nSPDXID: SPDXRef-source\n'
            + 'FileChecksum: SHA1: ' + digest + '\nLicenseConcluded: NOASSERTION\n'
            + 'LicenseInfoInFile: LGPL-3.0-only\nLicenseInfoInFile: GPL-3.0-only\n'
            + 'FileCopyrightText: <text>Fixture copyright</text>\n\n')
        source_inventory = SourceInventory(fixture)
        assert source_inventory.match(datafile, 'lgpl')['allowed'] is None
        datafile.write_bytes(b'changed asset bytes')
        assert not source_inventory.match(datafile, 'lgpl')['exact_source_match']
    try:
        inventory.require(['QtCore', 'QtGraphs'], 'lgpl')
    except ValueError:
        pass
    else:
        raise AssertionError('GPL module entered an LGPL-option distribution')
    receipt = dict(passed=True, qt='6.12.0', lgpl=lgpl, gpl=gpl,
        comprehensive_lgpl_profile=True, actual_binary_checksum=True, modified_binary_rejected=True,
        separate_code_generators=[qsb, rcc],
        boundary='Qt module/license selection from actual SPDX evidence; complete file notices, source delivery and runtime deployment are separate required checks')
    (work / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print('QT612_RUNTIME_LICENSES_OK module_evidence=1 gpl_separation=1 unknown_rejection=1')


if __name__ == '__main__':
    main()
