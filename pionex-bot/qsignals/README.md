# Q-Signals Reference Layer

This folder makes `autobot_pionex` self-contained for Q-Signals reference data.

The execution signal remains local:

```text
Pionex klines -> three-kingdoms signal -> flip-only state machine -> risk checks -> order action
```

The bundled Q-Signals snapshots are only an external reference:

```text
qsignals/data/*.json -> reference score -> confirm / conflict / neutral
```

Rules:

- `confirm`: reference LONG/SHORT agrees with local direction.
- `conflict`: reference clearly opposes local direction.
- `neutral`: mixed, weak, missing, or local direction is HOLD.

The signal manager writes this advisory result into each bot state under
`qsignals_reference`. It does not replace `sig_state` or `current_direction`.

