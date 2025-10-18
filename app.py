"""Streamlit application for interactive PDF-based questioning."""
from __future__ import annotations

import base64
import html
import io
import re
from dataclasses import dataclass
from typing import List, Sequence

import pandas as pd
import streamlit as st
from PyPDF2 import PdfReader

# --- Text processing helpers -------------------------------------------------
STOPWORDS = {
    "a",
    "about",
    "above",
    "after",
    "again",
    "against",
    "all",
    "am",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "being",
    "below",
    "between",
    "both",
    "but",
    "by",
    "could",
    "did",
    "do",
    "does",
    "doing",
    "down",
    "during",
    "each",
    "few",
    "for",
    "from",
    "further",
    "had",
    "has",
    "have",
    "having",
    "he",
    "her",
    "here",
    "hers",
    "herself",
    "him",
    "himself",
    "his",
    "how",
    "i",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "itself",
    "let",
    "me",
    "more",
    "most",
    "my",
    "myself",
    "no",
    "nor",
    "not",
    "of",
    "off",
    "on",
    "once",
    "only",
    "or",
    "other",
    "our",
    "ours",
    "ourselves",
    "out",
    "over",
    "own",
    "same",
    "she",
    "should",
    "so",
    "some",
    "such",
    "than",
    "that",
    "the",
    "their",
    "theirs",
    "them",
    "themselves",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "to",
    "too",
    "under",
    "until",
    "up",
    "very",
    "was",
    "we",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "whom",
    "why",
    "will",
    "with",
    "would",
    "you",
    "your",
    "yours",
    "yourself",
    "yourselves",
}


@dataclass
class Segment:
    """Represents the smallest unit of study extracted from the PDF."""

    title: str
    content: str

    @property
    def display_label(self) -> str:
        return self.title or "Untitled segment"


@dataclass
class Question:
    """Question paired with an expected answer string or list of keywords."""

    prompt: str
    expected: Sequence[str] | str

    def as_display(self) -> str:
        return self.prompt


@dataclass
class ResponseRecord:
    """Stores a learner's response for later review."""

    section: str
    question: str
    expected: str
    answer: str
    is_correct: bool


# --- Parsing -----------------------------------------------------------------

def normalise_whitespace(text: str) -> str:
    cleaned = text.replace("\r", "\n")
    cleaned = re.sub(r"\u00a0", " ", cleaned)
    cleaned = re.sub(r"\s+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def split_into_paragraphs(text: str) -> List[str]:
    paragraphs = [para.strip() for para in re.split(r"\n\s*\n", text) if para.strip()]
    return paragraphs


def detect_segment_title(lines: Sequence[str]) -> tuple[str, Sequence[str]]:
    if not lines:
        return "", []
    first_line = lines[0].strip()
    if first_line and (first_line.isupper() or first_line.endswith(":")):
        return first_line.title(), lines[1:]
    return "", lines


def extract_segments(pdf_bytes: bytes) -> List[Segment]:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    segments: List[Segment] = []

    for page in reader.pages:
        raw_text = page.extract_text() or ""
        page_text = normalise_whitespace(raw_text)
        for paragraph in split_into_paragraphs(page_text):
            lines = [line.strip() for line in paragraph.splitlines() if line.strip()]
            if not lines:
                continue
            title, body_lines = detect_segment_title(lines)
            body = " ".join(body_lines).strip() if body_lines else lines[0]
            if not body:
                continue
            if not title:
                title = f"Section {len(segments) + 1}"
            segments.append(Segment(title=title, content=body))

    return segments


# --- Question generation & scoring -------------------------------------------

def candidate_words(text: str) -> List[str]:
    words = re.findall(r"[A-Za-z][A-Za-z'-]{2,}", text)
    return [word for word in words if word.lower() not in STOPWORDS]


def generate_question(content: str) -> Question:
    sentences = re.split(r"(?<=[.!?])\s+", content)
    for sentence in sentences:
        if len(sentence.split()) < 8:
            continue
        candidates = candidate_words(sentence)
        if not candidates:
            continue
        target = max(candidates, key=len)
        blanked = re.sub(rf"\b{re.escape(target)}\b", "_____", sentence, count=1)
        prompt = f"Complete the sentence by filling in the missing word:\n\n> {blanked.strip()}"
        return Question(prompt=prompt, expected=target.lower())

    keywords = candidate_words(content)
    if not keywords:
        keywords = re.findall(r"[A-Za-z]{4,}", content)
    top_keywords = sorted(set(word.lower() for word in keywords), key=keywords.count, reverse=True)[:3]
    prompt = "List one of the key terms or concepts that appear in this section."
    return Question(prompt=prompt, expected=tuple(top_keywords) if top_keywords else ("",))


def normalise_answer(answer: str) -> List[str]:
    return [word.lower() for word in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", answer)]


def evaluate_answer(answer: str, expected: Sequence[str] | str) -> bool:
    response_tokens = normalise_answer(answer)
    if isinstance(expected, str):
        return expected in response_tokens
    return any(token in response_tokens for token in expected if token)


def format_expected(expected: Sequence[str] | str) -> str:
    if isinstance(expected, str):
        return expected
    filtered = [item for item in expected if item]
    if not filtered:
        return "(no reference keywords)"
    if len(filtered) == 1:
        return filtered[0]
    return ", ".join(filtered)


# --- Streamlit state helpers -------------------------------------------------

def initialise_session() -> None:
    st.session_state.setdefault("segments", [])
    st.session_state.setdefault("pdf_bytes", b"")
    st.session_state.setdefault("pdf_name", "")
    st.session_state.setdefault("current_index", 0)
    st.session_state.setdefault("records", [])
    st.session_state.setdefault("answers", {})


def load_pdf(uploaded_file) -> None:
    pdf_bytes = uploaded_file.getvalue()
    if st.session_state.get("pdf_name") == uploaded_file.name and st.session_state.get("pdf_bytes") == pdf_bytes:
        return

    segments = extract_segments(pdf_bytes)
    st.session_state.update(
        {
            "segments": segments,
            "pdf_bytes": pdf_bytes,
            "pdf_name": uploaded_file.name,
            "current_index": 0,
            "records": [None] * len(segments),
            "answers": {},
        }
    )


def record_response(index: int, question: Question, answer: str, is_correct: bool) -> None:
    expected_display = format_expected(question.expected)
    record = ResponseRecord(
        section=st.session_state.segments[index].display_label,
        question=question.prompt,
        expected=expected_display,
        answer=answer,
        is_correct=is_correct,
    )
    st.session_state.records[index] = record
    st.session_state.answers[index] = answer


def move_to_index(index: int) -> None:
    st.session_state.current_index = max(0, min(index, len(st.session_state.segments) - 1))


# --- UI components -----------------------------------------------------------

def display_pdf(pdf_bytes: bytes) -> None:
    if not pdf_bytes:
        return
    base64_pdf = base64.b64encode(pdf_bytes).decode("utf-8")
    pdf_display = f"""
    <iframe
        src="data:application/pdf;base64,{base64_pdf}"
        width="100%"
        height="600"
        style="border: 1px solid #DDD;"
        type="application/pdf"
    ></iframe>
    """
    st.markdown(pdf_display, unsafe_allow_html=True)


def display_current_segment(index: int, question: Question) -> None:
    segment = st.session_state.segments[index]
    st.markdown(f"### {segment.display_label}")
    scrollable_box = (
        f"<div style='max-height: 240px; overflow-y: auto; padding: 1rem; "
        f"border: 1px solid #e1e5ef; border-radius: 0.5rem; background: #f9fafb;'>"
        f"{html.escape(segment.content)}"
        "</div>"
    )
    st.markdown(scrollable_box, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("#### Question")
    st.markdown(question.as_display())

    stored_answer = st.session_state.answers.get(index, "")
    with st.form(key=f"answer_form_{index}"):
        user_answer = st.text_area("Your answer", value=stored_answer, height=120)
        submitted = st.form_submit_button("Submit answer")

    if submitted:
        is_correct = evaluate_answer(user_answer, question.expected)
        record_response(index, question, user_answer, is_correct)
        st.session_state.answers[index] = user_answer

    if record := st.session_state.records[index]:
        feedback = "✅ Correct!" if record.is_correct else "❌ Not quite right."
        st.info(f"{feedback}\n\nExpected: {record.expected}")

    col_prev, col_next = st.columns(2)
    with col_prev:
        if st.button("Previous section", disabled=index == 0):
            move_to_index(index - 1)
    with col_next:
        if st.button("Next section", disabled=index >= len(st.session_state.segments) - 1):
            move_to_index(index + 1)


def display_progress() -> None:
    records = [record for record in st.session_state.records if record]
    if not records:
        return

    summary_df = pd.DataFrame(
        {
            "Section": [record.section for record in records],
            "Question": [record.question for record in records],
            "Expected": [record.expected for record in records],
            "Your answer": [record.answer for record in records],
            "Correct": ["Yes" if record.is_correct else "No" for record in records],
        }
    )

    st.markdown("## Review your progress")
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    csv_data = summary_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download results as CSV",
        data=csv_data,
        file_name=f"{st.session_state.pdf_name or 'results'}.csv",
        mime="text/csv",
    )


# --- Application -------------------------------------------------------------

def main() -> None:
    st.set_page_config(page_title="PUCHO - PDF Questioner", layout="wide")
    initialise_session()

    st.title("PUCHO")
    st.caption("Interactive practice tool for learning directly from PDFs.")

    with st.sidebar:
        st.header("Document")
        uploaded_file = st.file_uploader("Upload a PDF", type=["pdf"])
        if uploaded_file is not None:
            load_pdf(uploaded_file)
            if st.session_state.segments:
                st.success(f"Loaded {len(st.session_state.segments)} sections from the PDF.")
        else:
            st.session_state.segments = []
            st.session_state.records = []
            st.session_state.answers = {}
            st.session_state.current_index = 0

        if st.session_state.segments:
            st.markdown("---")
            st.subheader("Navigate")
            options = {
                f"{idx + 1}. {segment.display_label}": idx
                for idx, segment in enumerate(st.session_state.segments)
            }
            selection = st.selectbox(
                "Jump to section", options.keys(), index=st.session_state.current_index
            )
            move_to_index(options[selection])

    if not st.session_state.segments:
        st.info("Upload a PDF from the sidebar to begin your study session.")
        return

    col_pdf, col_question = st.columns((1.1, 1))

    with col_pdf:
        st.markdown("### Document viewer")
        display_pdf(st.session_state.pdf_bytes)

    with col_question:
        current_index = st.session_state.current_index
        segment = st.session_state.segments[current_index]
        question = generate_question(segment.content)
        display_current_segment(current_index, question)

    display_progress()


if __name__ == "__main__":
    main()
