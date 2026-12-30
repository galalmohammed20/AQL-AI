"""Rule-based task classification for AQL AI."""

import re
import unicodedata

from dataclasses import dataclass
from enum import StrEnum


class TaskCategory(StrEnum):

    GENERAL = "general"
    CODING = "coding"
    NETWORKING = "networking"
    MATHEMATICS = "mathematics"
    WRITING = "writing"
    MIXED = "mixed"


class TaskComplexity(StrEnum):

    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"


CATEGORY_TERMS = {
    TaskCategory.CODING: frozenset({
        "python", "java", "javascript",
        "code", "programming", "function",
        "algorithm", "fastapi", "debug",
        "بايثون", "برمجة", "كود",
        "خوارزمية", "دالة"
    }),

    TaskCategory.NETWORKING: frozenset({
        "tcp", "udp", "dns", "ip",
        "firewall", "router", "network",
        "routing", "wireshark",
        "الشبكات", "شبكة", "التوجيه",
        "البروتوكول", "الشبكة"
    }),

    TaskCategory.MATHEMATICS: frozenset({
        "math", "equation", "integral",
        "derivative", "matrix",
        "رياضيات", "معادلة", "تكامل",
        "مشتقة", "مصفوفة"
    }),

    TaskCategory.WRITING: frozenset({
        "essay", "article", "email",
        "report", "summary",
        "مقال", "تقرير", "رسالة",
        "ملخص"
    }),
}


ANALYTICAL_TERMS = frozenset({
    "compare", "analyze", "design",
    "architecture", "debug", "optimize",
    "evaluate", "implement",
    "حلل", "قارن", "صمم",
    "تصميم", "تحليل", "تقييم",
    "نفذ", "طور"
})


COMPLEX_TERMS = frozenset({
    "audit", "refactor", "prove",
    "orchestrate", "threat",
    "تدقيق", "برهن", "تهديدات",
    "معمارية"
})


@dataclass(frozen=True, slots=True)
class TaskAnalysis:

    category: TaskCategory

    complexity: TaskComplexity

    score: int

    signals: tuple[str, ...]


class TaskClassifier:

    @staticmethod
    def tokenize(content: str) -> list[str]:

        normalized = unicodedata.normalize(
            "NFKC",
            content
        ).casefold()

        normalized = "".join(
            character
            for character in normalized
            if not unicodedata.combining(character)
            and character != "\u0640"
        )

        return re.findall(
            r"[^\W_]+",
            normalized
        )

    def classify(
        self,
        content: str
    ) -> TaskAnalysis:

        if not isinstance(content, str):

            raise TypeError(
                "Task content must be text"
            )

        if not content.strip():

            raise ValueError(
                "Task content cannot be blank"
            )

        if len(content) > 4000:

            raise ValueError(
                "Task content exceeds maximum length"
            )

        tokens = self.tokenize(content)

        terms = set(tokens)

        categories = [
            category
            for category, keywords in CATEGORY_TERMS.items()
            if terms & keywords
        ]

        score = 0

        signals = []

        if not categories:

            category = TaskCategory.GENERAL

        elif len(categories) == 1:

            category = categories[0]

        else:

            category = TaskCategory.MIXED

            score += 1

            signals.append("multiple_domains")

        if terms & ANALYTICAL_TERMS:

            score += 1

            signals.append("analytical_task")

        if terms & COMPLEX_TERMS:

            score += 2

            signals.append("advanced_task")

        if len(tokens) >= 150:

            score += 2

            signals.append("very_long_request")

        elif len(tokens) >= 60:

            score += 1

            signals.append("long_request")

        if (
            content.count("\n") >= 5
            or "```" in content
        ):

            score += 1

            signals.append("structured_input")

        if score >= 3:

            complexity = TaskComplexity.COMPLEX

        elif score >= 1:

            complexity = TaskComplexity.MODERATE

        else:

            complexity = TaskComplexity.SIMPLE

        return TaskAnalysis(
            category=category,
            complexity=complexity,
            score=score,
            signals=tuple(signals)
        )
