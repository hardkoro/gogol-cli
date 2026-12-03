"""Parse exhibition data from a folder of .docx files."""

from __future__ import annotations

import os
import re
import zipfile
from xml.etree import ElementTree as ET

import typer

from gogol_cli.exhibition.schemas import BibInfo, ParsedBook, ParsedExhibition

_WNS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_ANS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_RNS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
# Placeholder paragraph "[[IMG:file.jpg]]"; the service swaps it for an uploaded <img>.
IMG_MARK = "[[IMG:"

# Quote pairs (open, close) that may wrap exhibition titles.
# «» must be first so it is detected before being re-wrapped.
_QUOTE_PAIRS = [
    ("\u00ab", "\u00bb"),  # «»
    ("\u201c", "\u201d"),  # ""
    ("\u201e", "\u201c"),  # „"
    ("\u2018", "\u2019"),  # ''
    ('"', '"'),
    ("'", "'"),
]


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------


def _collapse_spaces(text: str) -> str:
    """Replace non-breaking spaces, then collapse runs of spaces to one."""
    text = text.replace("\xa0", " ")
    text = re.sub(r" {2,}", " ", text)
    return text.strip()


def _sentence_case(text: str) -> str:
    """Lowercase everything then capitalise the first alphabetic character."""
    lowered = text.lower()
    for i, ch in enumerate(lowered):
        if ch.isalpha():
            return lowered[:i] + ch.upper() + lowered[i + 1 :]
    return lowered


def _normalize_title(raw: str) -> str:
    """Normalise exhibition title: strip wrapping quotes, apply sentence case
    if ALL CAPS, then always wrap the result in «»."""
    text = raw.strip()

    inner = text
    for open_q, close_q in _QUOTE_PAIRS:
        if inner.startswith(open_q) and inner.endswith(close_q) and len(inner) > len(open_q):
            inner = inner[len(open_q) : -len(close_q)]
            break

    if any(c.isalpha() for c in inner) and inner == inner.upper():
        inner = _sentence_case(inner)

    return f"\u00ab{inner}\u00bb"


def _paragraphs_to_html(paragraphs: list[str]) -> str:
    return "\n".join(f"<p>{p}</p>" for p in paragraphs if p)


def _first_sentence(text: str) -> str:
    """Return text up to and including the first sentence-ending punctuation."""
    match = re.search(r"[.!?]", text)
    if match:
        return text[: match.start() + 1]
    return text


# ---------------------------------------------------------------------------
# docx helpers
# ---------------------------------------------------------------------------


def _get_paragraphs(
    tree: ET.ElementTree[ET.Element], rels: dict[str, str] | None = None
) -> list[str]:
    """Extract collapsed, stripped, non-empty paragraph texts.

    With *rels* (rId -> media filename), an embedded image yields an
    ``IMG_MARK`` placeholder entry just before its paragraph's text.
    """
    ns = {"w": _WNS}
    result = []
    for p in tree.findall(".//w:p", ns):
        for blip in p.iter(f"{{{_ANS}}}blip"):
            name = (rels or {}).get(blip.get(f"{{{_RNS}}}embed", ""))
            if name:
                result.append(f"{IMG_MARK}{name}]]")
        runs = p.findall(".//w:t", ns)
        text = "".join(r.text or "" for r in runs)
        text = _collapse_spaces(text)
        if text:
            result.append(text)
    return result


def _extract_image(zf: zipfile.ZipFile) -> tuple[bytes, str] | None:
    """Return (bytes, filename) for the first image found in a docx zip."""
    for name in zf.namelist():
        if name.startswith("word/media/"):
            return zf.read(name), os.path.basename(name)
    return None


def _extract_all_images(path: str) -> list[tuple[bytes, str]]:
    """Return every (bytes, filename) embedded in a docx, in media-name order."""
    with zipfile.ZipFile(path) as zf:
        names = sorted(
            (n for n in zf.namelist() if n.startswith("word/media/")),
            key=lambda n: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", n)],
        )
        return [(zf.read(n), os.path.basename(n)) for n in names]


def _is_author_line(text: str) -> bool:
    """Heuristic: 'Lastname, Firstname [Middlename]' — no publication markers."""
    if ". -" in text or " / " in text or " : " in text:
        return False
    return bool(re.match(r"^\w[\w\s]*,\s+\w", text))


def _is_isbn_line(text: str) -> bool:
    """Detect a standalone 'ISBN 978-...' line."""
    return bool(re.match(r"^ISBN\b", text.strip(), re.IGNORECASE))


def _extract_isbn(paragraphs: list[str]) -> tuple[list[str], list[str]]:
    """Split *paragraphs* into (isbn_lines, remaining_paragraphs).

    ISBN paragraphs belong in the bib record, not the description, so
    callers append them to ``BibInfo.full_text`` and drop them from the
    description paragraphs.
    """
    isbn_lines = [p for p in paragraphs if _is_isbn_line(p)]
    rest = [p for p in paragraphs if not _is_isbn_line(p)]
    return isbn_lines, rest


def _append_isbn_to_bib(bib: BibInfo, isbn_lines: list[str]) -> BibInfo:
    """Return *bib* with any ISBN lines appended to its full-text bib record."""
    if not isbn_lines:
        return bib
    full_text = " ".join([bib.full_text, *isbn_lines])
    return bib.model_copy(update={"full_text": full_text})


# ---------------------------------------------------------------------------
# Bib parsing
# ---------------------------------------------------------------------------


def _parse_bib(author_line: str | None, bib_line: str) -> BibInfo:
    bib = bib_line.strip()

    # Year: prefer the year in `. - City : Publisher, Year` position,
    # which avoids picking up date ranges embedded in titles (e.g. 1941-1945).
    year_match = re.search(
        r"\.\s*-\s*[^:\n]+:\s*[^,\n]+,\s*(1[89]\d{2}|20\d{2})\b",
        bib,
    )
    if not year_match:
        year_match = re.search(r"\b(1[89]\d{2}|20\d{2})\b", bib)
    year = year_match.group(1) if year_match else ""

    # City and publisher: `. - CITY : PUBLISHER`
    city_pub_match = re.search(
        r"\.\s*-\s*(?!\d)((?:[^:\-\n]|(?<=\w)-(?=\w))+?)\s*:\s*((?:[^,;\-\n]|(?<=\w)-(?=\w))+?)(?:,\s*\d{4}|[.;]|-\s*\d)",
        bib,
    )
    city = city_pub_match.group(1).strip() if city_pub_match else ""
    publisher = city_pub_match.group(2).strip() if city_pub_match else ""

    # Title: everything before first ` / ` or `. - `
    title_match = re.match(r"^(.+?)(?:\s*/\s+|\.\s+-\s)", bib)
    title = title_match.group(1).strip() if title_match else bib.split(". ")[0].strip()

    author = author_line.strip() if author_line else ""

    return BibInfo(
        title=title,
        author=author,
        city=city,
        publisher=publisher,
        year=year,
        full_text=bib,
    )


# ---------------------------------------------------------------------------
# Interactive prompts
# ---------------------------------------------------------------------------


def _prompt_title(title: str) -> str:
    typer.echo(f"\nParsed exhibition title: {title}")
    return typer.prompt("Exhibition title", default=title)


def _prompt_bib(bib: BibInfo, book_index: int) -> BibInfo:
    typer.echo(f"\n--- Book {book_index} ---")
    typer.echo(f"  Bib line: {bib.full_text}")
    title = typer.prompt("  Title (element name)", default=bib.title)
    author = typer.prompt("  Author (prop 31)", default=bib.author)
    city = typer.prompt("  City abbreviation (prop 57)", default=bib.city)
    publisher = typer.prompt("  Publisher (prop 58)", default=bib.publisher)
    year = typer.prompt("  Year (prop 59)", default=bib.year)
    return bib.model_copy(
        update={
            "title": title,
            "author": author,
            "city": city,
            "publisher": publisher,
            "year": year,
        }
    )


# ---------------------------------------------------------------------------
# Per-file parsers
# ---------------------------------------------------------------------------


def _extract_quote_block(rest: list[str], start_idx: int) -> tuple[str | None, int]:
    """Scan paragraphs from start_idx for a quote block.

    Returns (blockquote_html | None, next_idx).
    """
    idx = start_idx
    quote_lines: list[str] = []
    in_quote = False
    attribution: str | None = None

    while idx < len(rest):
        para = rest[idx]
        has_open = "\u00ab" in para
        has_close = "\u00bb" in para

        if not in_quote:
            if has_open:
                in_quote = True
                quote_lines.append(para)
                idx += 1
                if has_close:
                    if idx < len(rest):
                        attribution = rest[idx]
                        idx += 1
                    break
            else:
                break
        else:
            quote_lines.append(para)
            idx += 1
            if has_close:
                if idx < len(rest):
                    attribution = rest[idx]
                    idx += 1
                break

    if not quote_lines:
        return None, start_idx

    quote_text = " ".join(quote_lines)
    quote_text = re.sub(r"\u00bb[.!?,;]*$", "\u00bb", quote_text)
    attr_line = f"\t {attribution}" if attribution else ""
    html = (
        f'<blockquote style="text-align:right">\n'
        f"\t {quote_text} <br>\n"
        f" <br>\n"
        f"{attr_line}\n"
        f"</blockquote>"
    )
    return html, idx


def _parse_title_file(path: str) -> tuple[str, str, str]:
    """Parse the first docx into (title, detail_text_html, preview_text_html).

    Structure detected:
    - Para 0: title (becomes element name)
    - Para 1 (optional): sub-header wrapped in parentheses → <h2>
    - Next paras: optional quote block wrapped in <blockquote>
    - Remaining paras: body <p> elements.
    """
    with zipfile.ZipFile(path) as zf:
        with zf.open("word/document.xml") as f:
            tree = ET.parse(f)
        with zf.open("word/_rels/document.xml.rels") as f:
            rels = {
                r.get("Id", ""): os.path.basename(r.get("Target", ""))
                for r in ET.parse(f).getroot()
                if r.get("Type", "").endswith("/image")
            }
    paragraphs = _get_paragraphs(tree, rels)
    if not paragraphs:
        raise ValueError(f"Empty title file: {path}")

    title = _normalize_title(paragraphs[0])
    rest = paragraphs[1:]
    idx = 0
    html_parts: list[str] = []

    if rest and rest[0].startswith("(") and rest[0].endswith(")"):
        html_parts.append(f"<h2>{rest[0][1:-1].strip()}</h2>")
        idx = 1

    blockquote, idx = _extract_quote_block(rest, idx)
    if blockquote:
        html_parts.append(blockquote)

    body = rest[idx:]
    html_parts.extend(f"<p>{p}</p>" for p in body if p)

    detail_text = "\n".join(html_parts)
    text_body = [p for p in body if not p.startswith(IMG_MARK)]
    preview_text = f"<p>{text_body[0]}</p>" if text_body else ""
    return title, detail_text, preview_text


def _parse_illustration_file(path: str) -> tuple[bytes, str]:
    """Return (image_bytes, filename) from the illustration docx."""
    with zipfile.ZipFile(path) as zf:
        result = _extract_image(zf)
    if result is None:
        raise ValueError(f"No image found in illustration file: {path}")
    return result


def _parse_book_file(path: str, sort: int) -> ParsedBook:
    with zipfile.ZipFile(path) as zf:
        img_result = _extract_image(zf)
        with zf.open("word/document.xml") as f:
            tree = ET.parse(f)

    if img_result is None:
        raise ValueError(f"No image found in book file: {path}")
    cover_data, cover_filename = img_result

    paragraphs = _get_paragraphs(tree)

    # Stray leading dots/spaces (".Автор, Имя") break author and title detection.
    if paragraphs:
        paragraphs[0] = paragraphs[0].lstrip(". ")
    if len(paragraphs) > 1 and _is_author_line(paragraphs[0]):
        author_line: str | None = paragraphs[0]
        bib_line = paragraphs[1]
        desc_paragraphs = paragraphs[2:]
    else:
        author_line = None
        bib_line = paragraphs[0] if paragraphs else ""
        desc_paragraphs = paragraphs[1:]

    isbn_lines, desc_paragraphs = _extract_isbn(desc_paragraphs)
    bib = _append_isbn_to_bib(_parse_bib(author_line, bib_line), isbn_lines)
    description = _paragraphs_to_html(desc_paragraphs)
    preview_text = f"<p>{_first_sentence(desc_paragraphs[0])}</p>" if desc_paragraphs else ""

    return ParsedBook(
        cover_data=cover_data,
        cover_filename=cover_filename,
        bib=bib,
        description=description,
        preview_text=preview_text,
        sort=sort,
    )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def parse_exhibition_folder(folder_path: str) -> ParsedExhibition:
    """Parse a folder of .docx files into a ParsedExhibition.

    Displays interactive prompts so the user can confirm or correct the
    parsed exhibition title and per-book bibliographic fields.
    """
    # Files may sit directly in the folder or in arbitrarily named subfolders;
    # numbering is global across them, so work with paths relative to folder_path.
    all_docx = [
        os.path.relpath(os.path.join(root, f), folder_path)
        for root, _, files in os.walk(folder_path)
        for f in files
        if f.endswith(".docx") and not f.startswith("~$")
    ]

    numbered = sorted(
        (f for f in all_docx if os.path.basename(f)[0].isdigit()),
        key=lambda f: int(re.match(r"^(\d+)", os.path.basename(f)).group(1)),  # type: ignore[union-attr]
    )
    unnumbered = sorted(f for f in all_docx if not os.path.basename(f)[0].isdigit())

    if not numbered:
        raise ValueError(f"No numbered .docx files found in: {folder_path}")
    if not unnumbered:
        raise ValueError("No unnumbered illustration .docx file found.")

    title_file = numbered[0]
    book_files = numbered[1:]
    illustration_file = unnumbered[0]

    # --- Title & description ---
    title_path = os.path.join(folder_path, title_file)
    title, detail_text, preview_text = _parse_title_file(title_path)
    detail_images = _extract_all_images(title_path)
    title = _prompt_title(title)

    # --- Illustration ---
    illus_data, illus_filename = _parse_illustration_file(
        os.path.join(folder_path, illustration_file)
    )

    # --- Books ---
    books: list[ParsedBook] = []
    for i, book_file in enumerate(book_files, start=1):
        book = _parse_book_file(os.path.join(folder_path, book_file), sort=i * 10)
        confirmed_bib = _prompt_bib(book.bib, i)
        books.append(book.model_copy(update={"bib": confirmed_bib}))

    return ParsedExhibition(
        title=title,
        detail_text=detail_text,
        preview_text=preview_text,
        detail_images=detail_images,
        illustration_data=illus_data,
        illustration_filename=illus_filename,
        books=books,
    )
