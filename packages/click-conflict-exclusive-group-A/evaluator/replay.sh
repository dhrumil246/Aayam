#!/bin/sh
FACTORY_OFFLINE=1 python -m factory replay "$(dirname "$0")/.."
