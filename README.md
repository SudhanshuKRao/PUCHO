# PUCHO

PUCHO (PDF Questioner) is a Streamlit web application that helps students work
through textbooks or lecture notes one section at a time. Upload any PDF and
PUCHO will break it into bite-sized segments, generate quick recall questions,
and keep score as you review the entire document.

## Features

- 📄 **In-browser PDF viewer** – read the source material while you answer.
- 🧠 **Automatic structure detection** – paragraphs and headings are converted
  into study sections.
- ❓ **Auto-generated questions** – each section comes with a fill-in-the-blank
  or keyword prompt.
- ✅ **Instant feedback** – responses are marked correct or incorrect on the
  spot.
- 📊 **Progress dashboard** – review every section, your answers, and download a
  CSV to keep studying later.

## Getting started

1. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Launch the Streamlit development server:

   ```bash
   streamlit run app.py
   ```

3. Open the provided URL in your browser (typically
   `http://localhost:8501`).

4. Upload a PDF from the sidebar to begin. Use the navigation list to move
   between sections or the **Next section** button to progress sequentially.

## How answers are graded

For each section PUCHO generates either a fill-in-the-blank prompt (when the
text contains a good candidate sentence) or a keyword recall prompt. A response
is marked correct when it includes the expected missing word or any of the
highlighted keywords. The summary table lists the accepted answer so you can
revisit tricky sections later.

## Notes and limitations

- Text extraction quality depends on the source PDF. Scanned images without
  selectable text will not work.
- Question generation is heuristic-based and meant to encourage active recall,
  not to replace human-written assessments.
- Large PDFs may take a few seconds to process; progress feedback appears in the
  sidebar once parsing is complete.
