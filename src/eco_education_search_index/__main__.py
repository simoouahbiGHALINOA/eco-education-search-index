"""Run a synthetic activity ledger example."""

import gc
import os
from tempfile import mkstemp

from . import EcoEducationSearchIndexStore


def main() -> None:
    descriptor, database = mkstemp(suffix=".sqlite")
    os.close(descriptor)
    try:
        store = EcoEducationSearchIndexStore(database)
        record = store.append({"kind": "activity", "status": "active"})
        print(record)
        print(f"verified={store.verify()}")
    finally:
        gc.collect()
        if os.path.exists(database):
            os.unlink(database)


if __name__ == "__main__":
    main()
