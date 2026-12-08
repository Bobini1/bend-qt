#!/usr/bin/env python3
"""Exercise the published error contract on the macOS and Linux build hosts."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'generator'))
import lifetime
import qt_targets
from target_templates import effect_template


def main():
    templates = ROOT / 'generator/templates'
    darwin = sys.platform == 'darwin'
    # Values from the finite Bend policy tables. Non-errno decisions 1 and 2
    # intentionally share their numeric values with ordinary errors.
    policies = {name: [] for name, *_ in lifetime.POLICIES}
    policies.update(future_take=[11, 61], cleanup_install=[95], cleanup_access=[16, 116],
                    video_epoch=[116], sampled_reply=[22], scoped=[0, 1, 2])
    with patch.object(sys, 'platform', 'darwin'):
        abi = qt_targets.abi((templates / 'abi.h').read_text(), 1)
        tables = lifetime.cpp_tables(policies)
    if 'bqt_darwin_native_error((int)code)' not in effect_template('macos-arm64'):
        raise AssertionError('The macOS callback result bypasses error translation')
    if 'bqt_darwin_public_error(r->error)' not in effect_template('macos-arm64'):
        raise AssertionError('The macOS request result bypasses error translation')
    if 'bqt_darwin_' in effect_template('linux-x86_64'):
        raise AssertionError('The Linux effect includes Darwin error transport')

    # Use the system SDK on macOS. Other CI hosts exercise the two critical
    # collisions explicitly: Darwin ENOSYS=78 and ESTALE=70.
    simulate = '' if darwin else '''
#undef ENOSYS
#define ENOSYS 78
#undef ESTALE
#define ESTALE 70
'''
    source = '#include <stdint.h>\n#include <stddef.h>\n#include <errno.h>\n' + simulate + abi + tables + '''
#include <assert.h>
#include <limits.h>
int main(void) {
    assert(bqt_darwin_native_error(38) == ENOSYS);
    assert(bqt_darwin_public_error(ESTALE) == 116);
    assert(bqt_darwin_public_error(ELIBACC) == 79);
    for (int code = 0; code <= 65535; ++code) {
        int native = bqt_darwin_native_error(code);
        assert(native != BQT_HANDLER_WAITS);
        assert(bqt_darwin_public_error(native) == code);
    }
    assert(bqt_darwin_native_error(78) != ENOSYS);
    assert(bqt_darwin_public_error(bqt_darwin_native_error(INT_MAX)) == INT_MAX);
    assert(lifetime_future_take[0] == EAGAIN && lifetime_future_take[1] == ENODATA);
    assert(lifetime_cleanup_install[0] == ENOTSUP && lifetime_cleanup_access[0] == EBUSY);
    assert(lifetime_video_epoch[0] == ESTALE && lifetime_cleanup_access[1] == ESTALE);
    assert(lifetime_sampled_reply[0] == EINVAL);
    assert(lifetime_scoped[0] == 0 && lifetime_scoped[1] == 1 && lifetime_scoped[2] == 2);
}
'''
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / 'errors.cpp').write_text(source)
        binary = root / 'errors'
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++17', root / 'errors.cpp',
                        '-o', binary], check=True)
        subprocess.run([binary], check=True)
    print('PASS macOS error transport, callback round trips and native policy tables')


if __name__ == '__main__':
    main()
