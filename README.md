# OligoBot | Oligosoft Medical Intelligence Platform

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

OligoBot is an experimental medical intelligence platform focused on clinical laboratory sciences. The web interface is an independent access channel; Telegram provides convenient access through a familiar platform. Public hosting of the web service is not currently announced.

## Open-source edition

This repository contains the published research and software baseline (10.5 series), available under the MIT license. It supports exploration of medical information retrieval, citations, laboratory-oriented workflows and web and messaging interfaces. See [release notes](CHANGELOG.md) and [public roadmap](ROADMAP.md) for historical context.

## Research direction

| Research area | Objective |
| --- | --- |
| Medical Lore Engine (MLE) | Evidence-oriented medical knowledge retrieval and organization |
| Shared Core | Consistent coordination of specialized intelligence components |
| Model independence | Reduce dependence on any single language model or provider |
| Clinical RAG | Improve relevance, provenance and traceability of medical evidence |
| Morphology | Investigate structured observations from laboratory imagery |
| Specialized engines | Support laboratory reasoning, education and workflows |

These are research and development objectives, not claims of completed clinical validation. The next-generation proprietary implementation is not part of this public edition.

```mermaid
flowchart TD
 W[Web interface] --> P[Medical intelligence platform]
 T[Telegram interface] --> P
 P --> K[Medical knowledge and evidence]
 P --> E[Specialized research capabilities]
 K --> O[Evidence-oriented output]
 E --> O
```

## Academic collaboration

We welcome academic discussion of medical information retrieval, evidence quality, reproducibility, multilingual evaluation and laboratory education. See [Academic overview](docs/ACADEMIC_OVERVIEW.md) for research questions and evaluation boundaries. Use GitHub Issues for non-sensitive questions; do not submit patient information or credentials.

## Safety and scope

Research software only; not a validated diagnostic device or substitute for professional judgment. No clinical accuracy or deployment readiness is claimed. Medical source materials and datasets are subject to their own rights and are not automatically covered by the software license.

## License and publication boundary

The published source remains MIT licensed. New proprietary components, unpublished research, private datasets and internal architecture are not included or licensed by this repository. Previously granted MIT rights remain unchanged. See [publication policy](docs/PUBLICATION_POLICY.md).
