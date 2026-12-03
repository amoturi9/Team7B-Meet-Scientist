#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if ! command -v brew >/dev/null || ! brew --prefix libsodium >/dev/null 2>&1; then
  echo 'Install the password library first: brew install libsodium'
  exit 1
fi
sodium_prefix="$(brew --prefix libsodium)"
if ! brew list --versions openssl@3 >/dev/null 2>&1; then
  echo 'Install the cryptography library first: brew install openssl@3'
  exit 1
fi
openssl_prefix="$(brew --prefix openssl@3)"
mkdir -p build
clang++ -std=c++17 -pthread -Ibackend/include -I"$sodium_prefix/include" -I"$openssl_prefix/include" backend/src/main.cpp -L"$sodium_prefix/lib" -L"$openssl_prefix/lib" -lsodium -lsqlite3 -lcrypto -o build/server
exec ./build/server
