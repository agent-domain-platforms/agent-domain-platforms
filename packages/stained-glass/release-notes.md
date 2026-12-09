# Stained glass platform 0.1.0a2

## Changes

- `reassign-material` gives one piece a material ID registered by the initial
  model. Its input can be the current revision or a candidate based on that
  revision. The new candidate records the immediate source, retains its geometry,
  and can be validated and committed independently. Existing operation receipts
  and version references remain usable.
- Validation retains known materials with zero assigned area. The recovery example
  keeps the requested seam at x=80 mm. It rejects the first candidate at
  4,800 mm² of amber against a 4,200 mm² cap, reassigns the left piece, and validates
  the new candidate with the original caps. The result is 0 mm² amber and 6,000 mm²
  blue in one committed revision.
- The independent SVG and DXF readers report material areas computed from their
  parsed labels and contours. The public recovery task supplies goals and
  constraints for a separate agent consumer to solve.

## Verification

The source recovery workflow was executed on Windows with Python 3.12, Shapely
2.1.2 and ezdxf 1.4.3. Both outputs independently yielded a blue area of 6,000 mm²
and piece areas of 4,800 mm² and 1,200 mm². The prior revision remained current
until the recovered candidate was committed. The reproducible integration suite
also covers stale evidence, operation-ID replay/conflict, Alpha 1 store
compatibility and detection of changed export material labels.

All 15 integration tests passed with the wheel installed offline in an isolated
Windows environment, without importing from the source tree.

A store created by the local 0.1.0a1 wheel was reopened by 0.1.0a2. Three old
receipts replayed unchanged, its pending candidate and validation committed,
and a subsequent reassignment passed with the original material limits.

```sh
python -m unittest discover -s tests -v
python -m build --no-isolation
```

The build command requires `build`, `setuptools>=77` and `wheel` in the selected
environment. The runtime requires Python 3.11+, Shapely 2.1.2 and ezdxf 1.4.3.
An offline install needs wheels for the runtime dependencies.

## Candidate installation

Install a locally built candidate from the package folder:

```sh
python -m pip install dist/agent_domain_stained_glass-0.1.0a2-py3-none-any.whl
adp-stained-glass capabilities
```

The planned GitHub tag is [v0.1.0-alpha.2](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.2).
Once the release asset is available at that tag, the planned installation URL is:

```sh
python -m pip install "https://github.com/agent-domain-platforms/agent-domain-platforms/releases/download/v0.1.0-alpha.2/agent_domain_stained_glass-0.1.0a2-py3-none-any.whl"
```

The supported input remains two axis-aligned rectangles in mm with one full-height
vertical seam. Material registration, curves, general artwork imports and
physical fabrication checks remain unsupported. Agent discovery and selection
performance have yet to be measured.
