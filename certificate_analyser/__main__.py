"""Allow running as `python -m certificate_analyser`."""

from .cli import main
import sys

sys.exit(main())
