"""Command-line ingestion entry point.

Usage:
    python -m scripts.ingest --dry-run
    python -m scripts.ingest --reset
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from app.config import get_settings
from app.errors import AppError
from app.rag.ingest import ingest_corpus


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ingest data/knowledge into the Pinecone knowledge base."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete every vector in the namespace before upserting.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Load and chunk documents without calling NVIDIA or Pinecone.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the ingestion report as JSON.",
    )
    return parser


async def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    report = await ingest_corpus(
        settings,
        reset=args.reset,
        dry_run=args.dry_run,
        log=lambda message: None if args.json else print(message, flush=True),
    )

    if args.json:
        print(report.model_dump_json(indent=2))
        return 0

    print("")
    print("Ingestion summary")
    print(f"  Source files      : {report.files}")
    print(f"  Document segments : {report.documents}")
    print(f"  Chunks            : {report.chunks}")
    if report.dry_run:
        print("  Mode              : dry run (nothing embedded)")
        for item in report.preview:
            print(f"    - {item['source']} :: {item['section']} ({item['chars']} chars)")
    else:
        print(f"  Vectors upserted  : {report.upserted}")
        if report.index:
            print(f"  Index             : {report.index.name} ({report.index.dimension} dims)")
            print(f"  Vectors in index  : {report.index.vector_count}")

    if report.skipped:
        print("  Skipped files     :")
        for reason in report.skipped:
            print(f"    - {reason}")

    print("")
    print("Done. Start the API with: uvicorn app.main:app --reload")
    return 0


def main() -> int:
    args = build_parser().parse_args()
    try:
        return asyncio.run(run(args))
    except AppError as exc:
        print(f"error: {exc.message}", file=sys.stderr)
        if exc.detail:
            print(f"detail: {exc.detail}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
