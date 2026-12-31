#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PATH="$HOME/.bend/bin:$PATH"
export CC=clang-19
mkdir -p build

bend version
bend tests/setup/hello.bend --check-only
bend PROOF.bend --verdict
bend tests/setup/hello.bend -o build/hello
./build/hello
bend tests/setup/parallel.bend -o build/parallel
result=$(./build/parallel +RTS --threads 2)
printf 'CPU parallel result: %s\n' "$result"
test "$result" = 65536
