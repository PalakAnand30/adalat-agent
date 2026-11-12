"""Allow `python -m adalat_agent` as well as the installed command."""

from adalat_agent.cli import main

raise SystemExit(main())
