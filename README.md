# factory

A Factory for Software.

A Beamtalk application.

## Status

The runtime is being built in phases (see `SPEC.md`). `FactoryStore` loads and
watches a factory tree. **Automations aren't supported yet:** no trigger
provider is registered, so a factory with an automation, enabled or not, is
refused at load.

## Building

```bash
just build
```

## Testing

```bash
just test
```

## Running

```bash
just run
```

## License

Apache-2.0 -- Copyright 2026 James Casey
