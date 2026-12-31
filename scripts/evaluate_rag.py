"""Retrieval quality and performance evaluation."""

import json
import math

from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from backend.app.memory.runtime import (
    build_persistent_container
)


DOCUMENTS = {
    "dns.txt": (
        "DNS resolves domain names into IP addresses. "
        "Recursive resolvers cache DNS records."
    ),
    "tcp.txt": (
        "TCP provides reliable ordered delivery "
        "using acknowledgements and retransmission."
    ),
    "udp.txt": (
        "UDP is connectionless and is commonly used "
        "for low-latency datagram communication."
    ),
    "firewall.txt": (
        "A firewall filters incoming and outgoing "
        "network traffic according to security rules."
    ),
    "tls.txt": (
        "TLS protects network communication "
        "through encryption and authentication."
    ),
    "sqlite.txt": (
        "SQLite is an embedded relational database "
        "supporting transactions and persistent storage."
    ),
    "arabic_dns.txt": (
        "نظام أسماء النطاقات يترجم أسماء المواقع "
        "إلى عناوين بروتوكول الإنترنت."
    ),
    "arabic_network.txt": (
        "الموجه يربط الشبكات المختلفة "
        "ويحدد مسار حزم البيانات."
    ),
    "arabic_security.txt": (
        "المصادقة متعددة العوامل تعزز حماية "
        "الحسابات باستخدام أكثر من وسيلة للتحقق."
    ),
    "arabic_backup.txt": (
        "النسخ الاحتياطي يحافظ على البيانات "
        "ويساعد في استعادتها بعد فقدانها."
    ),
}


QUERIES = [
    ("DNS records and recursive resolvers", "dns.txt"),
    ("TCP acknowledgements retransmission", "tcp.txt"),
    ("UDP connectionless datagrams", "udp.txt"),
    ("firewall traffic filtering", "firewall.txt"),
    ("TLS encryption authentication", "tls.txt"),
    ("SQLite relational database", "sqlite.txt"),
    ("نظام أسماء النطاقات", "arabic_dns.txt"),
    ("الموجه ومسار حزم البيانات", "arabic_network.txt"),
    ("المصادقة متعددة العوامل", "arabic_security.txt"),
    ("النسخ الاحتياطي واستعادة البيانات", "arabic_backup.txt"),
]


METHODS = (
    "keyword",
    "vector",
    "hybrid",
    "reranked"
)


def percentile(values, percentage):

    ordered = sorted(values)

    index = max(
        0,
        math.ceil(len(ordered) * percentage / 100) - 1
    )

    return ordered[index]


def evaluate(service, method):

    hit1 = 0
    hit3 = 0

    reciprocal_ranks = []

    for query, expected in QUERIES:

        hits = service.search(
            query,
            method=method,
            limit=3
        )

        sources = [hit.source for hit in hits]

        rank = (
            sources.index(expected) + 1
            if expected in sources
            else None
        )

        hit1 += rank == 1

        hit3 += rank is not None

        reciprocal_ranks.append(
            1 / rank if rank else 0
        )

    return {
        "hit_at_1": hit1 / len(QUERIES),
        "hit_at_3": hit3 / len(QUERIES),
        "mrr_at_3": (
            sum(reciprocal_ranks) / len(QUERIES)
        )
    }


def benchmark(service, method):

    latencies = []

    for _ in range(10):

        for query, _ in QUERIES:

            started = perf_counter()

            service.search(
                query,
                method=method,
                limit=3
            )

            latencies.append(
                (perf_counter() - started) * 1000
            )

    return {
        "requests": len(latencies),
        "median_ms": median(latencies),
        "p95_ms": percentile(latencies, 95),
        "maximum_ms": max(latencies)
    }


def main():

    print("AQL AI - RAG Evaluation")
    print("=" * 65)

    report = {
        "documents": len(DOCUMENTS),
        "queries": len(QUERIES),
        "methods": {}
    }

    with TemporaryDirectory() as directory:

        root = Path(directory)

        documents = root / "documents"

        container = build_persistent_container(
            database_path=root / "memory.sqlite3",
            provider_name="echo",
            knowledge_root=documents,
            knowledge_database_path=(
                root / "knowledge.sqlite3"
            )
        )

        service = container.knowledge_service

        started = perf_counter()

        for filename, content in DOCUMENTS.items():

            (documents / filename).write_text(
                content,
                encoding="utf-8"
            )

            service.index_document(filename)

        report["indexing_ms"] = (
            (perf_counter() - started) * 1000
        )

        print("Documents:", len(DOCUMENTS))
        print("Evaluation queries:", len(QUERIES))

        print(
            "Indexing time:",
            f"{report['indexing_ms']:.2f} ms"
        )

        for method in METHODS:

            quality = evaluate(service, method)

            performance = benchmark(service, method)

            report["methods"][method] = {
                **quality,
                **performance
            }

            print(f"\n===== {method.upper()} =====")

            print(
                "Hit@1:",
                f"{quality['hit_at_1']:.2%}"
            )

            print(
                "Hit@3:",
                f"{quality['hit_at_3']:.2%}"
            )

            print(
                "MRR@3:",
                f"{quality['mrr_at_3']:.4f}"
            )

            print(
                "Median latency:",
                f"{performance['median_ms']:.3f} ms"
            )

            print(
                "P95 latency:",
                f"{performance['p95_ms']:.3f} ms"
            )

        unrelated = [
            "volcanic magma planetary geology",
            "وصفات المعجنات والحلويات"
        ]

        report["unrelated_queries"] = {}

        for query in unrelated:

            report["unrelated_queries"][query] = {
                method: len(
                    service.search(
                        query,
                        method=method,
                        limit=3
                    )
                )
                for method in METHODS
            }

    report["acceptance"] = (
        report["methods"]["reranked"]["hit_at_3"] >= 0.8
    )

    output = Path("data/phase10-evaluation.json")

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    output.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("\nEvaluation report:", output)

    if not report["acceptance"]:

        raise RuntimeError(
            "Reranked retrieval baseline was not met"
        )

    print("RAG Evaluation: PASSED")
    print("RAG Benchmark: COMPLETED")


if __name__ == "__main__":

    main()
