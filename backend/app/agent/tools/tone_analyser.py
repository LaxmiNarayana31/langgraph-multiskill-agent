import re

from langchain_core.tools import tool


@tool
def tone_analyser_tool(text: str) -> str:
    """
    Analyse tone: sentiment (positive/neutral/negative) and
    formality (formal/semi-formal/informal).
    """
    words = re.findall(r"\b\w+\b", text.lower())
    formal_markers = {
        "therefore",
        "consequently",
        "furthermore",
        "henceforth",
        "pursuant",
        "whereby",
        "herein",
    }
    informal_markers = {
        "gonna",
        "wanna",
        "kinda",
        "sorta",
        "yeah",
        "nope",
        "cool",
        "awesome",
        "stuff",
        "things",
    }
    positive_words = {
        "great",
        "excellent",
        "good",
        "wonderful",
        "amazing",
        "helpful",
        "clear",
        "effective",
    }
    negative_words = {
        "bad",
        "poor",
        "unclear",
        "confusing",
        "wrong",
        "difficult",
        "problem",
        "issue",
        "error",
    }

    formal_score = sum(1 for w in words if w in formal_markers)
    informal_score = sum(1 for w in words if w in informal_markers)
    pos_score = sum(1 for w in words if w in positive_words)
    neg_score = sum(1 for w in words if w in negative_words)

    if formal_score > informal_score + 1:
        formality = "formal"
    elif informal_score > formal_score + 1:
        formality = "informal"
    else:
        formality = "semi-formal"

    if pos_score > neg_score + 1:
        sentiment = "positive"
    elif neg_score > pos_score + 1:
        sentiment = "negative"
    else:
        sentiment = "neutral"

    avg_sentence_length = len(words) / max(
        1, text.count(".") + text.count("!") + text.count("?")
    )

    return (
        f"Formality: {formality} (formal markers: {formal_score}, informal: {informal_score})\n"
        f"Sentiment: {sentiment} (positive signals: {pos_score}, negative: {neg_score})\n"
        f"Avg sentence length: {avg_sentence_length:.1f} words"
    )
