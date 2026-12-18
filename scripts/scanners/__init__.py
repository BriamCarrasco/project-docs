"""Stack scanners. `generic` always runs; each module in STACK_SCANNERS runs when its `applies(ctx)` is true.
Add a stack: create a module with NAME, applies(ctx) and scan(ctx) (see base.py) and list it here."""
from . import angular, flutter, nodejs, python, react_native, rust, spring_boot, sqlite

# spring_boot first: it sets ctx.flags["spring"] so the generic pass leaves Java routes to it.
STACK_SCANNERS = [spring_boot, nodejs, python, flutter, angular, react_native, rust, sqlite]
