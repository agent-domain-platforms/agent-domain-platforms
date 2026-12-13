# Third-party notices and provenance

Original release code, documentation, and `examples/two-rectangles.json` are licensed under Apache-2.0, as directed for this release. This does not relicense third-party libraries or research materials.

## Locally authored code reused in the release

The geometric validator, straight-polygon edit operations, exporters, and independent SVG/DXF output checks derive from previously authored local experiments. Their historical project-relative locations are:

- `workstreams/stained_glass/geometry_probe_20261209/geometry_probe.py`
- `workstreams/stained_glass/geometry_probe_20261209/io_probe.py`
- `workstreams/stained_glass/geometry_probe_20261209/verify_outputs.py`
- The immediate reused snapshots are the corresponding files under `workstreams/stained_glass/real_patterns_20261209/engine_snapshot/`.

Those earlier experiments had no explicit redistribution license at that stage. The release's original authored code is now Apache-2.0 under the release instruction; no third-party implementation is being relicensed. The release keeps the necessary local code inside this package and does not import those historical directories. The I/O code is scoped to exporters in this release, not a general source-pattern importer.

The release adapts the snapshot in three places. The two-piece geometry validator measures intersection area directly. The SVG exporter preserves float coordinates on round-trip. The independent reader retains distinct vertices and checks SVG seam metadata. No source pattern data is embedded in these adaptations.

Only code is reused from the research stage. No Lucent, Pigeon, Castle, commercial pattern, community photo, PDF, extracted pattern geometry, or other research corpus asset is distributed here. The two-rectangle fixture was authored synthetically for this release; it has no claimed fabrication history. Previously downloaded free patterns were not thereby licensed for OSS redistribution.

## External runtime dependencies

These dependencies are installed separately by the package manager, not vendored as source trees or native binaries in this package. Their own distributions carry the applicable license texts. Version requirements are specified by `pyproject.toml`; the versions below identify the prior geometry environment inspected for this notice and are not a claim about every future installation.

| Component | Use | License and attribution | Evidence |
| --- | --- | --- | --- |
| Shapely 2.1.2 | Polygon validity, intersections, unions and related geometry | BSD-3-Clause. Copyright (c) 2007 Sean C. Gillies; 2019 Casper van der Wel; 2007–2022 Shapely Contributors. | Installed `shapely-2.1.2.dist-info/licenses/LICENSE.txt`; [upstream license](https://github.com/shapely/shapely/blob/main/LICENSE.txt). |
| GEOS 3.13.1 in the inspected Shapely environment | Native geometry engine used by Shapely | LGPL 2.1 notice carried by the inspected wheel. GEOS remains a separately licensed dependency; Apache-2.0 does not replace its license. | Installed Shapely `licenses/LICENSE_GEOS`; [GEOS source and license](https://github.com/libgeos/geos/blob/main/COPYING); [official releases](https://libgeos.org/usage/download/). |
| ezdxf 1.4.3 | DXF serialization | MIT. Copyright (c) 2020 Manfred Moitzi. | Installed `ezdxf-1.4.3.dist-info/licenses/LICENSE`; [upstream license](https://github.com/mozman/ezdxf/blob/master/LICENSE). |
| pypdf 6.21.4 | PDF page dictionaries and content-stream operators | BSD-3-Clause. | Installed `pypdf-6.21.4.dist-info/METADATA` SPDX license expression and bundled license. |

Transitive packages and platform-specific libraries can vary with the selected wheels and operating system. This notice is not a complete license manifest for a bundled Python environment. In particular, the inspected Windows Shapely wheel also contains a `LICENSE_win32` notice for Microsoft runtime files. This package does not redistribute that wheel or those binaries. Anyone preparing a combined binary distribution must retain the relevant dependency notices and satisfy the licenses of the exact artifacts included.

No upstream dependency, maker, or pattern author is represented as endorsing this package. No real-world fabrication approval, independent maker validation, or agent performance improvement is claimed by the synthetic examples.
