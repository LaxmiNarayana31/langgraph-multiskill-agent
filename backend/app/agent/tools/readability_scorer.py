import re

from langchain_core.tools import tool


def _count_syllables(word: str) -> int:
    word = word.lower()
    vowels = "aeiouy"
    count = sum(
        1
        for i, ch in enumerate(word)
        if ch in vowels and (i == 0 or word[i - 1] not in vowels)
    )
    if word.endswith("e") and count > 1:
        count -= 1
    return max(1, count)


@tool
def readability_scorer_tool(text: str) -> str:
    """
    Compute Flesch-Kincaid Grade Level and Gunning Fog Index for the given text.
    Returns scores and interpretation.
    """
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    words = re.findall(r"\b\w+\b", text)
    if not sentences or not words:
        return "Not enough text to score."

    num_sentences = len(sentences)
    num_words = len(words)
    syllable_counts = [_count_syllables(w) for w in words]
    num_syllables = sum(syllable_counts)
    complex_words = sum(1 for c in syllable_counts if c >= 3)

    fk_grade = (
        0.39 * (num_words / num_sentences)
        + 11.8 * (num_syllables / num_words)
        - 15.59
    )
    fog_index = 0.4 * (
        (num_words / num_sentences) + 100 * (complex_words / num_words)
    )

    return (
        f"Flesch-Kincaid Grade Level: {fk_grade:.1f} "
        f"(~grade {int(fk_grade)} reading level)\n"
        f"Gunning Fog Index: {fog_index:.1f} "
        f"({'easy' if fog_index < 12 else 'moderate' if fog_index < 17 else 'difficult'} readability)\n"
        f"Words: {num_words}, Sentences: {num_sentences}, "
        f"Avg words/sentence: {num_words/num_sentences:.1f}"
    )
