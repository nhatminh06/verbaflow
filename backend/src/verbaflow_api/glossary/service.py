import re

from verbaflow_api.glossary.models import GlossaryDetail
from verbaflow_api.glossary.retrieval import RetrievalMode, TerminologyRetriever
from verbaflow_api.translation.engine import Translation, TranslationEngine


class TerminologyTranslationService:
    def __init__(self, engine: TranslationEngine, retriever: TerminologyRetriever) -> None:
        self.engine, self.retriever = engine, retriever

    def translate(
        self,
        text: str,
        source: str,
        target: str,
        glossary: GlossaryDetail | None,
        mode: RetrievalMode,
    ) -> Translation:
        baseline = self.engine.translate(text, source, target)
        if glossary is None or not glossary.enabled:
            return baseline
        matches, latency = self.retriever.retrieve(text, glossary, source, target, mode)
        output, evidence, any_applied = baseline.text, [], False
        conflicts = self._conflicts(matches)
        for match in matches:
            if match.entry.source_term.casefold() in conflicts:
                evidence.append(match.metadata(False, "conflicting_preferred_terms"))
                continue
            preferred = match.entry.preferred_translation
            if self._contains(output, preferred, match.entry.case_sensitive):
                evidence.append(match.metadata(True, "preferred_already_present"))
                any_applied = True
                continue
            replacement = next(
                (
                    item
                    for item in match.entry.alternatives
                    if self._contains(output, item, match.entry.case_sensitive)
                ),
                None,
            )
            if replacement:
                output = self._replace(output, replacement, preferred, match.entry.case_sensitive)
                evidence.append(match.metadata(True, "validated_alternative_normalized"))
                any_applied = True
            else:
                evidence.append(match.metadata(False, "preferred_not_verified_in_output"))
        fallback = bool(matches) and not any_applied
        return Translation(
            output,
            baseline.model_id,
            baseline.input_truncated,
            tuple(evidence),
            glossary.glossary_id,
            glossary.revision,
            any_applied,
            fallback,
            latency,
        )

    @staticmethod
    def _conflicts(matches: list[object]) -> set[str]:
        translations: dict[str, set[str]] = {}
        for match in matches:
            entry = match.entry
            translations.setdefault(entry.source_term.casefold(), set()).add(
                entry.preferred_translation.casefold()
            )
        return {term for term, values in translations.items() if len(values) > 1}

    @staticmethod
    def _contains(text: str, term: str, case_sensitive: bool) -> bool:
        return (
            re.search(
                rf"(?<!\w){re.escape(term)}(?!\w)", text, 0 if case_sensitive else re.IGNORECASE
            )
            is not None
        )

    @classmethod
    def _replace(cls, text: str, old: str, new: str, case_sensitive: bool) -> str:
        return re.sub(
            rf"(?<!\w){re.escape(old)}(?!\w)",
            new,
            text,
            flags=0 if case_sensitive else re.IGNORECASE,
        )
