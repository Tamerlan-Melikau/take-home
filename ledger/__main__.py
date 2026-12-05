"""Allow ``python -m ledger``."""

from .cli import main

raise SystemExit(main())
